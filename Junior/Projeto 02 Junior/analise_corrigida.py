"""
Pricing de combustível (Reino Unido) — análise corrigida e reproduzível.

Correções em relação à versão anterior:
- A junção preço <-> posto é feita por `node_id` nas duas bases BRUTAS
  (a versão antiga juntava o `node_id` do preço contra o `id` numérico da
  base processada de postos, que não é a mesma chave; marca/região vinham vazias).
- Os ~371 mil registros são o TOTAL de ~60 dias, não registros diários.
- Nenhum número de margem/ganho é afirmado: a base não tem custo nem volume.

Método (resumo):
- Limpeza: preços fora da faixa plausível declarada de 80 a 250 pence são
  removidos e contados (são erros de registro, ex.: 0, 1, 1.990 pence).
- PCI (Price Competitiveness Index) = z-score do preço dentro de
  combustível x semana ISO. O ajuste por semana é necessário porque o preço
  subiu muito no período; um z-score do período inteiro misturaria "posto caro"
  com "registro feito no fim do período". PCI > 0 = acima da média daquele
  combustível naquela semana; PCI < 0 = abaixo.
- Agregações por marca/condado usam uma observação por posto x combustível
  (média do PCI do posto), para postos que atualizam preço mais vezes não
  pesarem mais. Só entram marcas/condados com pelo menos 30 postos.

Uso (da raiz do repositório):
    <python do venv> "Junior/Projeto 02 Junior/analise_corrigida.py"

Saídas: resultados/metricas.json, resultados/*.csv e figures/*.svg
nesta pasta do projeto.
"""

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJETO = Path(__file__).resolve().parent
REPO = PROJETO.parents[1]
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"

PRECO_MIN_PENCE = 80
PRECO_MAX_PENCE = 250
MIN_POSTOS_GRUPO = 30
COMBUSTIVEIS_PRINCIPAIS = ["E10", "B7_STANDARD"]
DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def normalizar_marca(nome):
    """Agrupa apenas variações óbvias da mesma bandeira.

    Critério: caixa alta/baixa, espaços e pontuação são ignorados
    (ex.: 'Bp'/'BP', 'EG ON THE MOVE'/'Eg On The Move'). Nomes compostos
    diferentes (ex.: 'Shell Harvest Energy', 'Asda Express') NÃO são fundidos
    com a bandeira principal, porque a base não documenta se são a mesma
    operação comercial.
    """
    if pd.isna(nome):
        return None
    chave = re.sub(r"[^a-z0-9]+", " ", str(nome).strip().casefold()).strip()
    chave = re.sub(r"\s+", " ", chave)
    exibicao = {
        "bp": "BP",
        "eg on the move": "EG On The Move",
        "sainsbury s": "Sainsbury's",
    }
    return exibicao.get(chave, chave.title())


def salvar_csv(df, nome):
    df.to_csv(RESULTADOS / nome, index=False)
    print(f"  resultados/{nome} ({len(df)} linhas)")


def main():
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)

    precos = pd.read_csv(
        REPO / "data/raw/price_history.csv", parse_dates=["recorded_at"]
    )
    postos = pd.read_csv(REPO / "data/raw/stations.csv")

    # ---------- Cobertura bruta ----------
    n_registros_brutos = len(precos)
    periodo_inicio = precos["recorded_at"].min()
    periodo_fim = precos["recorded_at"].max()
    postos_com_preco = precos["node_id"].nunique()
    postos_cadastro = postos["node_id"].nunique()
    overlap = len(set(precos["node_id"]) & set(postos["node_id"]))

    # ---------- Limpeza declarada ----------
    fora_da_faixa = ~precos["price_pence"].between(PRECO_MIN_PENCE, PRECO_MAX_PENCE)
    removidos = precos[fora_da_faixa]
    limpos = precos[~fora_da_faixa].copy()
    removidos_por_combustivel = (
        removidos.groupby("fuel_type").size().rename("removidos").reset_index()
    )

    # ---------- PCI: z-score dentro de combustível x semana ISO ----------
    iso = limpos["recorded_at"].dt.isocalendar()
    limpos["semana_iso"] = (
        iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    )
    grupo = limpos.groupby(["fuel_type", "semana_iso"])["price_pence"]
    limpos["pci"] = (limpos["price_pence"] - grupo.transform("mean")) / grupo.transform(
        "std"
    )
    # Desvio em pence vs. mediana do combustível na semana (leitura em dinheiro).
    limpos["desvio_pence_vs_mediana_semana"] = limpos["price_pence"] - grupo.transform(
        "median"
    )

    # ---------- Resumo por combustível (nível do registro) ----------
    por_combustivel = (
        limpos.groupby("fuel_type")
        .agg(
            registros=("price_pence", "size"),
            postos=("node_id", "nunique"),
            preco_medio_pence=("price_pence", "mean"),
            preco_mediano_pence=("price_pence", "median"),
            desvio_padrao_pence=("price_pence", "std"),
            p10_pence=("price_pence", lambda s: s.quantile(0.10)),
            p90_pence=("price_pence", lambda s: s.quantile(0.90)),
        )
        .reset_index()
        .sort_values("registros", ascending=False)
    )
    salvar_csv(por_combustivel.round(3), "preco_por_combustivel.csv")

    # Tendência semanal (mostra por que o PCI precisa do ajuste por semana).
    semanal = (
        limpos[limpos["fuel_type"].isin(COMBUSTIVEIS_PRINCIPAIS)]
        .groupby(["semana_iso", "fuel_type"])
        .agg(registros=("price_pence", "size"), preco_medio_pence=("price_pence", "mean"),
             preco_mediano_pence=("price_pence", "median"))
        .reset_index()
    )
    salvar_csv(semanal.round(3), "preco_medio_semanal.csv")

    # ---------- Uma observação por posto x combustível ----------
    posto_combustivel = (
        limpos.groupby(["node_id", "fuel_type"])
        .agg(
            registros=("price_pence", "size"),
            preco_medio_posto_pence=("price_pence", "mean"),
            pci_medio_posto=("pci", "mean"),
            desvio_medio_pence=("desvio_pence_vs_mediana_semana", "mean"),
        )
        .reset_index()
    )

    # Dispersão entre postos (preço médio do posto no período).
    dispersao = (
        posto_combustivel.groupby("fuel_type")["preco_medio_posto_pence"]
        .agg(
            postos="size",
            media="mean",
            p25=lambda s: s.quantile(0.25),
            mediana="median",
            p75=lambda s: s.quantile(0.75),
            p10=lambda s: s.quantile(0.10),
            p90=lambda s: s.quantile(0.90),
        )
        .reset_index()
    )
    dispersao["iqr_pence"] = dispersao["p75"] - dispersao["p25"]
    dispersao["amplitude_p90_p10_pence"] = dispersao["p90"] - dispersao["p10"]
    salvar_csv(dispersao.round(3), "dispersao_entre_postos.csv")

    # ---------- Junção correta por node_id nas bases brutas ----------
    cadastro = postos[["node_id", "brand_name", "city", "county"]].copy()
    cadastro["marca"] = cadastro["brand_name"].map(normalizar_marca)
    cadastro["condado"] = cadastro["county"].str.strip().str.upper()
    junto = posto_combustivel.merge(cadastro, on="node_id", how="left", validate="many_to_one")
    postos_juntados = junto.loc[junto["marca"].notna() | junto["condado"].notna(), "node_id"].nunique()

    def agregar_por(coluna, nome_arquivo):
        base = junto[junto["fuel_type"].isin(COMBUSTIVEIS_PRINCIPAIS)].dropna(subset=[coluna])
        agg = (
            base.groupby([coluna, "fuel_type"])
            .agg(
                postos=("node_id", "nunique"),
                preco_medio_posto_pence=("preco_medio_posto_pence", "mean"),
                pci_medio=("pci_medio_posto", "mean"),
                desvio_medio_pence_vs_mediana_semana=("desvio_medio_pence", "mean"),
            )
            .reset_index()
        )
        agg = agg[agg["postos"] >= MIN_POSTOS_GRUPO].sort_values(
            ["fuel_type", "pci_medio"], ascending=[True, False]
        )
        salvar_csv(agg.round(3), nome_arquivo)
        return agg

    por_marca = agregar_por("marca", "pci_por_marca.csv")
    por_condado = agregar_por("condado", "preco_por_condado.csv")

    # ---------- Dia da semana (ajustado pela semana) ----------
    limpos["dia_semana"] = limpos["recorded_at"].dt.day_of_week.map(
        dict(enumerate(DIAS_SEMANA))
    )
    por_dia = (
        limpos[limpos["fuel_type"].isin(COMBUSTIVEIS_PRINCIPAIS)]
        .groupby(["fuel_type", "dia_semana"])
        .agg(
            registros=("price_pence", "size"),
            preco_medio_pence=("price_pence", "mean"),
            desvio_medio_pence_vs_mediana_semana=(
                "desvio_pence_vs_mediana_semana",
                "mean",
            ),
            pci_medio=("pci", "mean"),
        )
        .reset_index()
    )
    por_dia["ordem"] = por_dia["dia_semana"].map({d: i for i, d in enumerate(DIAS_SEMANA)})
    por_dia = por_dia.sort_values(["fuel_type", "ordem"]).drop(columns="ordem")
    salvar_csv(por_dia.round(3), "preco_por_dia_semana.csv")

    # ---------- Métricas principais ----------
    def linha_combustivel(fuel):
        return por_combustivel.set_index("fuel_type").loc[fuel]

    metricas = {
        "fonte": "data/raw/price_history.csv + data/raw/stations.csv (origem não documentada no repositório)",
        "registros_brutos": int(n_registros_brutos),
        "periodo_inicio_utc": str(periodo_inicio),
        "periodo_fim_utc": str(periodo_fim),
        "dias_no_periodo": int((periodo_fim.normalize() - periodo_inicio.normalize()).days + 1),
        "postos_com_preco": int(postos_com_preco),
        "postos_no_cadastro": int(postos_cadastro),
        "postos_com_preco_e_cadastro_overlap": int(overlap),
        "postos_com_preco_sem_cadastro": int(postos_com_preco - overlap),
        "postos_cadastro_sem_preco": int(postos_cadastro - overlap),
        "limpeza": {
            "faixa_plausivel_pence": [PRECO_MIN_PENCE, PRECO_MAX_PENCE],
            "registros_removidos_fora_da_faixa": int(fora_da_faixa.sum()),
            "registros_apos_limpeza": int(len(limpos)),
            "removidos_por_combustivel": removidos_por_combustivel.set_index("fuel_type")[
                "removidos"
            ].astype(int).to_dict(),
        },
        "pci": "z-score do preço dentro de combustível x semana ISO; agregações por marca/condado usam 1 observação por posto x combustível",
        "min_postos_por_grupo": MIN_POSTOS_GRUPO,
        "postos_juntados_marca_ou_condado": int(postos_juntados),
        "condado_ausente_no_cadastro": int(postos["county"].isna().sum()),
        "marca_ausente_no_cadastro": int(postos["brand_name"].isna().sum()),
        "por_combustivel": {
            fuel: {
                "registros": int(linha_combustivel(fuel)["registros"]),
                "postos": int(linha_combustivel(fuel)["postos"]),
                "preco_medio_pence": round(float(linha_combustivel(fuel)["preco_medio_pence"]), 2),
                "preco_mediano_pence": round(float(linha_combustivel(fuel)["preco_mediano_pence"]), 2),
            }
            for fuel in por_combustivel["fuel_type"]
        },
        "dispersao_entre_postos": {
            row.fuel_type: {
                "postos": int(row.postos),
                "iqr_preco_medio_posto_pence": round(float(row.iqr_pence), 2),
                "p10_pence": round(float(row.p10), 2),
                "mediana_pence": round(float(row.mediana), 2),
                "p90_pence": round(float(row.p90), 2),
            }
            for row in dispersao.itertuples()
        },
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("  resultados/metricas.json")

    # ---------- Figuras (SVG) ----------
    plt.rcParams.update({"font.size": 10})

    fig, ax = plt.subplots(figsize=(8, 4.2))
    for fuel in COMBUSTIVEIS_PRINCIPAIS:
        d = semanal[semanal["fuel_type"] == fuel]
        ax.plot(d["semana_iso"], d["preco_medio_pence"], marker="o", label=fuel)
    ax.set_title("Preço médio semanal (pence) — E10 e B7_STANDARD")
    ax.set_ylabel("pence por litro")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURAS / "preco_medio_semanal.svg", format="svg")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6), sharex=True)
    for ax, fuel in zip(axes, COMBUSTIVEIS_PRINCIPAIS):
        d = por_marca[por_marca["fuel_type"] == fuel]
        extremos = pd.concat([d.head(6), d.tail(6)]).drop_duplicates()
        cores = ["#c0392b" if v > 0 else "#2471a3" for v in extremos["pci_medio"]]
        ax.barh(extremos["marca"], extremos["pci_medio"], color=cores)
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_title(f"PCI médio por marca — {fuel}\n(marcas com ≥{MIN_POSTOS_GRUPO} postos)")
        ax.set_xlabel("PCI médio (z-score na semana)")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURAS / "pci_por_marca.svg", format="svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.2))
    for fuel in COMBUSTIVEIS_PRINCIPAIS:
        d = por_dia[por_dia["fuel_type"] == fuel]
        ax.plot(
            d["dia_semana"],
            d["desvio_medio_pence_vs_mediana_semana"],
            marker="o",
            label=fuel,
        )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Desvio médio vs. mediana da semana, por dia da semana (pence)")
    ax.set_ylabel("pence")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURAS / "desvio_por_dia_semana.svg", format="svg")
    plt.close(fig)
    print("  figures/*.svg (3 figuras)")

    print(json.dumps(metricas, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

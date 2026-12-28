"""
Geomarketing da rede de postos (Reino Unido) — análise corrigida e reproduzível.

Correções em relação à versão anterior:
- Total é 7.828 postos (não 7.830); top 3 marcas somam ~39% (não ">40%").
- Fechados: 27 temporários e 0 permanentes (não "150+ inativos").
- Carregamento elétrico (EV) está AUSENTE em 100% dos registros de amenidades:
  é limite da fonte, não evidência de "gap de mercado/oceano azul".
- Nenhum LTV, payback ou desconto de aquisição é afirmado: a base não tem
  demanda, tráfego, preço, custo nem volume vendido.

Método (resumo):
- Normalização de marca: caixa alta/baixa, espaços e pontuação são ignorados
  (ex.: 'Bp'/'BP', 'EG ON THE MOVE'/'Eg On The Move'). Nomes compostos
  diferentes (ex.: 'Shell Harvest Energy', 'Asda Express') NÃO são fundidos
  com a bandeira principal, porque a base não documenta se são a mesma
  operação comercial. O antes/depois é reportado.
- Amenidades e combustíveis vêm como listas JSON; cada item vira contagem e
  percentual sobre o total de postos.
- "24h" = `is_24_hours` verdadeiro em TODOS os dias usuais da semana
  registrados em `opening_times` (também reportamos "24h em algum dia").

Uso (da raiz do repositório):
    <python do venv> "Junior/Projeto 01 Junior/analise_corrigida.py"

Saídas: resultados/metricas.json, resultados/*.csv e figures/*.svg
nesta pasta do projeto.
"""

import json
import re
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJETO = Path(__file__).resolve().parent
REPO = PROJETO.parents[1]
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"

ROTULOS_AMENIDADES = {
    "adblue_packaged": "AdBlue (embalado)",
    "customer_toilets": "Banheiro para clientes",
    "water_filling": "Água (enchimento)",
    "car_wash": "Lava-rápido",
    "adblue_pumps": "Bomba de AdBlue",
    "lpg_pumps": "Bomba de GLP",
}


def normalizar_marca(nome):
    """Agrupa apenas variações óbvias da mesma bandeira (ver docstring)."""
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


def parse_lista(valor):
    if pd.isna(valor):
        return []
    try:
        resultado = json.loads(valor)
        return resultado if isinstance(resultado, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def status_24h(valor):
    """Retorna (24h em todos os dias usuais, 24h em algum dia)."""
    if pd.isna(valor):
        return (False, False)
    try:
        dias = json.loads(valor).get("usual_days", {})
    except (json.JSONDecodeError, TypeError, AttributeError):
        return (False, False)
    flags = [bool(d.get("is_24_hours")) for d in dias.values() if isinstance(d, dict)]
    if not flags:
        return (False, False)
    return (all(flags), any(flags))


def salvar_csv(df, nome):
    df.to_csv(RESULTADOS / nome, index=False)
    print(f"  resultados/{nome} ({len(df)} linhas)")


def main():
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)

    postos = pd.read_csv(REPO / "data/raw/stations.csv")
    total = len(postos)

    # ---------- Marcas: antes/depois da normalização ----------
    postos["marca"] = postos["brand_name"].map(normalizar_marca)
    marcas_antes = int(postos["brand_name"].nunique(dropna=True))
    marcas_depois = int(postos["marca"].nunique(dropna=True))
    sem_marca = int(postos["brand_name"].isna().sum())

    por_marca = (
        postos["marca"].value_counts(dropna=True).rename_axis("marca").reset_index(name="postos")
    )
    por_marca["participacao_pct"] = (100 * por_marca["postos"] / total).round(2)
    por_marca["participacao_acumulada_pct"] = por_marca["participacao_pct"].cumsum().round(2)
    salvar_csv(por_marca, "postos_por_marca.csv")

    top3 = por_marca.head(3)
    top3_postos = int(top3["postos"].sum())
    top3_pct = round(100 * top3_postos / total, 2)

    # Variantes fundidas pela normalização (transparência do critério).
    variantes = (
        postos.dropna(subset=["brand_name"])
        .groupby("marca")["brand_name"]
        .agg(lambda s: sorted(set(s)))
        .reset_index()
    )
    variantes = variantes[variantes["brand_name"].map(len) > 1].copy()
    variantes["variantes_originais"] = variantes["brand_name"].map(lambda v: " | ".join(v))
    variantes["postos"] = variantes["marca"].map(
        por_marca.set_index("marca")["postos"]
    )
    salvar_csv(
        variantes[["marca", "postos", "variantes_originais"]].sort_values(
            "postos", ascending=False
        ),
        "marcas_variantes_agrupadas.csv",
    )

    # ---------- Amenidades e combustíveis ----------
    def contar_itens(coluna, rotulos=None):
        contador = Counter()
        for valor in postos[coluna]:
            contador.update(parse_lista(valor))
        linhas = [
            {
                "item": item,
                "rotulo": (rotulos or {}).get(item, item),
                "postos": n,
                "pct_dos_postos": round(100 * n / total, 2),
            }
            for item, n in contador.most_common()
        ]
        return pd.DataFrame(linhas), contador

    amenidades, contador_amenidades = contar_itens("amenities", ROTULOS_AMENIDADES)
    salvar_csv(amenidades, "amenidades.csv")
    combustiveis, _ = contar_itens("fuel_types")
    salvar_csv(combustiveis, "combustiveis_ofertados.csv")

    # EV: nenhum item de carregamento elétrico existe no vocabulário da fonte.
    itens_ev = [
        item
        for item in contador_amenidades
        if any(t in item.casefold() for t in ["ev", "electric", "charging", "charge"])
    ]
    postos_com_ev_registrado = int(sum(contador_amenidades[i] for i in itens_ev))

    # ---------- Horário 24h ----------
    flags_24h = postos["opening_times"].map(status_24h)
    postos["eh_24h_todos_dias"] = [f[0] for f in flags_24h]
    postos["eh_24h_algum_dia"] = [f[1] for f in flags_24h]
    n_24h_todos = int(postos["eh_24h_todos_dias"].sum())
    n_24h_algum = int(postos["eh_24h_algum_dia"].sum())

    # ---------- Fechados ----------
    fechados_temp = postos[postos["is_temporarily_closed"] == True]  # noqa: E712
    fechados_perm = postos[postos["is_permanently_closed"] == True]  # noqa: E712
    colunas_fechados = [
        "node_id", "trading_name", "brand_name", "marca", "city", "county",
        "postcode", "latitude", "longitude", "is_motorway", "is_supermarket",
        "is_temporarily_closed", "is_permanently_closed", "last_seen",
    ]
    salvar_csv(
        pd.concat([fechados_temp, fechados_perm])[colunas_fechados].sort_values(
            ["is_permanently_closed", "city"], ascending=[False, True]
        ),
        "postos_fechados.csv",
    )

    # ---------- Geografia ----------
    def top_geografia(coluna, nome_arquivo, limite=20):
        serie = postos[coluna].dropna().str.strip().str.upper()
        serie = serie[serie != ""]
        tabela = serie.value_counts().head(limite).rename_axis(coluna).reset_index(name="postos")
        tabela["pct_dos_postos_com_registro"] = (
            100 * tabela["postos"] / len(serie)
        ).round(2)
        tabela["pct_de_todos_os_postos"] = (100 * tabela["postos"] / total).round(2)
        salvar_csv(tabela, nome_arquivo)
        return tabela, int(len(serie))

    top_condados, com_condado = top_geografia("county", "postos_por_condado_top20.csv")
    top_cidades, com_cidade = top_geografia("city", "postos_por_cidade_top20.csv")

    # ---------- Perfil da rede ----------
    n_motorway = int((postos["is_motorway"] == True).sum())  # noqa: E712
    n_supermercado = int((postos["is_supermarket"] == True).sum())  # noqa: E712

    metricas = {
        "fonte": "data/raw/stations.csv (origem não documentada no repositório)",
        "total_postos": int(total),
        "marcas": {
            "nomes_distintos_antes_da_normalizacao": marcas_antes,
            "nomes_distintos_depois_da_normalizacao": marcas_depois,
            "postos_sem_marca_registrada": sem_marca,
            "criterio": "ignora caixa/espaços/pontuação; nomes compostos diferentes não são fundidos",
            "top3": [
                {
                    "marca": row.marca,
                    "postos": int(row.postos),
                    "participacao_pct": float(row.participacao_pct),
                }
                for row in top3.itertuples()
            ],
            "top3_postos": top3_postos,
            "top3_participacao_pct": top3_pct,
        },
        "amenidades_pct_dos_postos": {
            row.item: float(row.pct_dos_postos) for row in amenidades.itertuples()
        },
        "carregamento_eletrico": {
            "postos_com_registro": postos_com_ev_registrado,
            "itens_ev_no_vocabulario_da_fonte": itens_ev,
            "interpretacao": "campo ausente na fonte; não é medida de gap de mercado",
        },
        "combustiveis_ofertados_pct_dos_postos": {
            row.item: float(row.pct_dos_postos) for row in combustiveis.itertuples()
        },
        "horario_24h": {
            "todos_os_dias_usuais_postos": n_24h_todos,
            "todos_os_dias_usuais_pct": round(100 * n_24h_todos / total, 2),
            "algum_dia_postos": n_24h_algum,
            "algum_dia_pct": round(100 * n_24h_algum / total, 2),
        },
        "fechados": {
            "temporarios": int(len(fechados_temp)),
            "permanentes": int(len(fechados_perm)),
        },
        "perfil": {
            "rodovia_motorway_postos": n_motorway,
            "rodovia_motorway_pct": round(100 * n_motorway / total, 2),
            "supermercado_postos": n_supermercado,
            "supermercado_pct": round(100 * n_supermercado / total, 2),
        },
        "geografia": {
            "postos_com_condado_registrado": com_condado,
            "postos_sem_condado_registrado": int(total - com_condado),
            "postos_com_cidade_registrada": com_cidade,
            "postos_sem_cidade_registrada": int(total - com_cidade),
            "condado_top1": {
                "condado": str(top_condados.iloc[0]["county"]),
                "postos": int(top_condados.iloc[0]["postos"]),
            },
            "cidade_top1": {
                "cidade": str(top_cidades.iloc[0]["city"]),
                "postos": int(top_cidades.iloc[0]["postos"]),
            },
        },
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("  resultados/metricas.json")

    # ---------- Figuras (SVG) ----------
    plt.rcParams.update({"font.size": 10})

    fig, ax = plt.subplots(figsize=(8, 4.6))
    top10 = por_marca.head(10).iloc[::-1]
    ax.barh(top10["marca"], top10["postos"], color="#2471a3")
    for i, (n, pct) in enumerate(zip(top10["postos"], top10["participacao_pct"])):
        ax.text(n + 15, i, f"{n:,} ({pct:.1f}%)", va="center")
    ax.set_xlim(0, top10["postos"].max() * 1.22)
    ax.set_title(f"Postos por marca — top 10 (de {total:,} postos)")
    ax.set_xlabel("postos")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURAS / "postos_por_marca_top10.svg", format="svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.2))
    dados = amenidades.iloc[::-1]
    ax.barh(dados["rotulo"], dados["pct_dos_postos"], color="#1e8449")
    for i, pct in enumerate(dados["pct_dos_postos"]):
        ax.text(pct + 1, i, f"{pct:.1f}%", va="center")
    ax.set_xlim(0, 105)
    ax.set_title("Amenidades registradas (% dos postos)\nEV não consta no vocabulário da fonte")
    ax.set_xlabel("% dos postos")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURAS / "amenidades_registradas.svg", format="svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.6))
    dados = top_cidades.head(10).iloc[::-1]
    ax.barh(dados["city"], dados["postos"], color="#7d3c98")
    ax.set_title("Postos por cidade — top 10")
    ax.set_xlabel("postos")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURAS / "postos_por_cidade_top10.svg", format="svg")
    plt.close(fig)
    print("  figures/*.svg (3 figuras)")

    print(json.dumps(metricas, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

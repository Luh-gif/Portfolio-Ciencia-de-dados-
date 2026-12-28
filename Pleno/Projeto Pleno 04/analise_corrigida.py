"""
Segmentação de clientes — análise corrigida e reproduzível.

Uso (a partir da raiz do repositório):
    python "Pleno/Projeto Pleno 04/analise_corrigida.py"

Lê data/raw/consumer_shopping_trends.csv e grava tabelas em resultados/
e figuras SVG em figures/ (dentro desta pasta do projeto).

Decisões metodológicas (ver walkthrough.md para a justificativa completa):
- Sem corte cego de percentis: faltantes seriam imputados pela mediana
  (nesta base não há faltantes) e nenhum registro é removido por outlier,
  porque as variáveis são limitadas (notas 1-10, contagens e valores com
  teto observado) e aproximadamente simétricas.
- Padronização (StandardScaler) é usada SOMENTE para o K-Means; o perfil
  dos grupos é reportado nas unidades originais (medianas).
- O número de grupos k é escolhido pelo maior silhouette médio entre
  k=2..8 (amostra fixa de 5.000 registros, seed 42), com a inércia
  (cotovelo) reportada ao lado. Estabilidade é medida com o Adjusted
  Rand Index (ARI) entre a seed 42 e outras sementes.
- Variáveis categóricas (gender, city_tier, shopping_preference) não
  entram no K-Means; são usadas só para descrever a composição dos grupos.
- NÃO é RFV: não há recência nem histórico transacional nesta base.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

plt.rcParams["svg.fonttype"] = "none"  # texto de verdade no SVG, não desenho

SEED = 42
PROJETO = Path(__file__).resolve().parent
REPO = PROJETO.parents[1]
DADOS = REPO / "data" / "raw" / "consumer_shopping_trends.csv"
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"

ROTULOS = {
    "age": "Idade (anos)",
    "monthly_income": "Renda mensal (unidade monetária não documentada)",
    "daily_internet_hours": "Horas de internet/dia",
    "smartphone_usage_years": "Anos de uso de smartphone",
    "social_media_hours": "Horas de redes sociais/dia",
    "online_payment_trust_score": "Confiança em pagamento online (1-10)",
    "tech_savvy_score": "Familiaridade com tecnologia (1-10)",
    "monthly_online_orders": "Pedidos online/mês",
    "monthly_store_visits": "Visitas a loja/mês",
    "avg_online_spend": "Gasto médio online (unidade não documentada)",
    "avg_store_spend": "Gasto médio em loja (unidade não documentada)",
    "discount_sensitivity": "Sensibilidade a desconto (1-10)",
    "return_frequency": "Frequência de devolução",
    "avg_delivery_days": "Prazo médio de entrega (dias)",
    "delivery_fee_sensitivity": "Sensibilidade a frete (1-10)",
    "free_return_importance": "Importância de devolução grátis (1-10)",
    "product_availability_online": "Disponibilidade online percebida (1-10)",
    "impulse_buying_score": "Compra por impulso (1-10)",
    "need_touch_feel_score": "Necessidade de tocar no produto (1-10)",
    "brand_loyalty_score": "Lealdade à marca (1-10)",
    "environmental_awareness": "Consciência ambiental (1-10)",
    "time_pressure_level": "Pressão de tempo (1-10)",
}
CATEGORICAS = ["gender", "city_tier", "shopping_preference"]


def main() -> None:
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)

    df = pd.read_csv(DADOS)
    numericas = [c for c in df.columns if c not in CATEGORICAS]
    assert len(numericas) == 22, numericas

    # --- Qualidade dos dados: medir antes de tratar -------------------------
    faltantes = df.isna().sum()
    duplicados = int(df.duplicated().sum())
    assimetria = df[numericas].skew()
    corr = df[numericas].corr().abs().to_numpy(copy=True)
    np.fill_diagonal(corr, 0.0)

    # Tratamento: imputação pela mediana apenas se houver faltante
    # (aqui: nenhum). Nenhum corte de percentis e nenhuma remoção de
    # outlier: as escalas são limitadas e a assimetria é baixa.
    trabalho = df.copy()
    for col in numericas:
        if trabalho[col].isna().any():
            trabalho[col] = trabalho[col].fillna(trabalho[col].median())

    # Padronização só para o algoritmo (distância euclidiana não pode ser
    # dominada pela renda/gasto, que têm escala muito maior que notas 1-10).
    X = StandardScaler().fit_transform(trabalho[numericas])

    # --- Escolha de k: cotovelo (inércia) + silhouette, k = 2..8 -----------
    linhas_k, modelos = [], {}
    for k in range(2, 9):
        modelo = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit(X)
        modelos[k] = modelo
        sil = silhouette_score(X, modelo.labels_, sample_size=5000,
                               random_state=SEED)
        tamanhos = np.bincount(modelo.labels_, minlength=k)
        linhas_k.append({
            "k": k,
            "inercia": round(float(modelo.inertia_), 1),
            "silhouette_amostra_5000": round(float(sil), 4),
            "tamanhos_grupos": ";".join(str(int(t)) for t in tamanhos),
            "menor_grupo_pct": round(100 * tamanhos.min() / len(df), 2),
            "maior_grupo_pct": round(100 * tamanhos.max() / len(df), 2),
        })
        print(f"k={k}  inércia={modelo.inertia_:,.0f}  silhouette={sil:.4f}  "
              f"tamanhos={tamanhos.tolist()}")
    escolha_k = pd.DataFrame(linhas_k)
    escolha_k.to_csv(RESULTADOS / "escolha_k.csv", index=False)

    # Critério declarado: maior silhouette; em empate, o menor k.
    k_escolhido = int(escolha_k.loc[
        escolha_k["silhouette_amostra_5000"].idxmax(), "k"])
    modelo = modelos[k_escolhido]
    rotulos = modelo.labels_
    nomes = [f"Grupo {chr(65 + i)}" for i in range(k_escolhido)]
    trabalho["grupo"] = [nomes[r] for r in rotulos]
    print(f"k escolhido pelo critério (maior silhouette): {k_escolhido}")

    # --- Estabilidade: outra semente encontra os mesmos grupos? ------------
    linhas_estab = []
    for seed in [0, 1, 7, 123]:
        outro = KMeans(n_clusters=k_escolhido, random_state=seed,
                       n_init=10).fit_predict(X)
        ari = adjusted_rand_score(rotulos, outro)
        linhas_estab.append({"seed_comparada": seed,
                             "ari_vs_seed_42": round(float(ari), 4)})
        print(f"estabilidade seed {seed}: ARI={ari:.4f} (1=iguais, 0=acaso)")
    pd.DataFrame(linhas_estab).to_csv(
        RESULTADOS / "estabilidade_sementes.csv", index=False)

    # --- Perfil em unidades reais (medianas) --------------------------------
    medianas = trabalho.groupby("grupo")[numericas].median().T
    perfil = pd.DataFrame({"variavel": numericas,
                           "descricao": [ROTULOS[c] for c in numericas]})
    for nome in nomes:
        perfil[f"mediana_{nome}"] = [medianas.loc[c, nome] for c in numericas]
    perfil["mediana_geral"] = [trabalho[c].median() for c in numericas]
    perfil.to_csv(RESULTADOS / "perfil_grupos_medianas.csv", index=False)

    centroides = pd.DataFrame(modelo.cluster_centers_, columns=numericas,
                              index=nomes).T
    centroides.index.name = "variavel"
    centroides.round(4).to_csv(RESULTADOS / "centroides_padronizados.csv")

    # Composição categórica de cada grupo (% dentro do grupo)
    comp = []
    for cat in CATEGORICAS:
        tab = pd.crosstab(trabalho["grupo"], trabalho[cat], normalize="index") * 100
        for grupo in tab.index:
            for valor in tab.columns:
                comp.append({"variavel": cat, "valor": valor, "grupo": grupo,
                             "pct_dentro_do_grupo": round(float(tab.loc[grupo, valor]), 2)})
    pd.DataFrame(comp).to_csv(RESULTADOS / "composicao_categoricas.csv",
                              index=False)

    # --- Tamanho e participação aproximada no gasto online ------------------
    # Aproximação declarada: gasto médio online x pedidos online/mês.
    # Não é faturamento: não há transação, moeda nem período confirmados,
    # e as duas variáveis já entraram no agrupamento.
    trabalho["gasto_online_aproximado_mes"] = (
        trabalho["avg_online_spend"] * trabalho["monthly_online_orders"])
    total_gasto = trabalho["gasto_online_aproximado_mes"].sum()
    resumo = (trabalho.groupby("grupo")
              .agg(registros=("grupo", "size"),
                   gasto_aprox_total=("gasto_online_aproximado_mes", "sum"),
                   gasto_aprox_mediano=("gasto_online_aproximado_mes", "median"))
              .reset_index())
    resumo["pct_registros"] = (100 * resumo["registros"] / len(df)).round(2)
    resumo["pct_gasto_online_aproximado"] = (
        100 * resumo["gasto_aprox_total"] / total_gasto).round(2)
    resumo.to_csv(RESULTADOS / "tamanhos_e_gasto_aproximado.csv", index=False)

    # --- Figuras SVG ---------------------------------------------------------
    fig, eixos = plt.subplots(1, 2, figsize=(9, 3.6))
    eixos[0].plot(escolha_k["k"], escolha_k["inercia"], marker="o")
    eixos[0].set_xlabel("Número de grupos (k)")
    eixos[0].set_ylabel("Inércia (soma das distâncias²)")
    eixos[0].set_title("Cotovelo: a inércia cai sem quebra clara")
    eixos[0].grid(alpha=0.3)
    eixos[1].plot(escolha_k["k"], escolha_k["silhouette_amostra_5000"],
                  marker="o", color="tab:orange")
    eixos[1].axhline(0, color="gray", linewidth=0.8)
    eixos[1].set_xlabel("Número de grupos (k)")
    eixos[1].set_ylabel("Silhouette médio (amostra de 5.000)")
    eixos[1].set_title("Silhouette perto de zero em todo k")
    eixos[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURAS / "escolha_k.svg")
    plt.close(fig)

    # Diferença entre centróides (em desvios-padrão): mostra o que de fato
    # separa os grupos — e o quanto é pouco.
    if k_escolhido == 2:
        dif = (centroides[nomes[1]] - centroides[nomes[0]]).sort_values()
        fig, eixo = plt.subplots(figsize=(8, 6))
        cores = ["tab:red" if v < 0 else "tab:blue" for v in dif]
        eixo.barh([ROTULOS[c] for c in dif.index], dif.values, color=cores)
        eixo.axvline(0, color="gray", linewidth=0.8)
        eixo.set_xlabel(f"Centróide {nomes[1]} − centróide {nomes[0]} "
                        "(desvios-padrão da variável)")
        eixo.set_title("O que separa os dois grupos: quase só uma variável")
        fig.tight_layout()
        fig.savefig(FIGURAS / "diferenca_centroides.svg")
        plt.close(fig)

    fig, eixo = plt.subplots(figsize=(7, 3.8))
    pos = np.arange(len(resumo))
    eixo.bar(pos - 0.2, resumo["pct_registros"], width=0.4,
             label="% dos registros")
    eixo.bar(pos + 0.2, resumo["pct_gasto_online_aproximado"], width=0.4,
             label="% do gasto online aproximado*")
    eixo.set_xticks(pos, resumo["grupo"])
    eixo.set_ylabel("%")
    eixo.set_title("Tamanho dos grupos e participação no gasto aproximado")
    eixo.legend(frameon=False, fontsize=8)
    fig.text(0.01, -0.02, "* avg_online_spend × monthly_online_orders; "
             "aproximação, não faturamento.", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURAS / "tamanhos_e_gasto_aproximado.svg")
    plt.close(fig)

    # --- Métricas consolidadas ------------------------------------------------
    pref = df["shopping_preference"].value_counts(normalize=True) * 100
    metricas = {
        "registros": int(len(df)),
        "variaveis_numericas_no_kmeans": numericas,
        "variaveis_categoricas_so_para_perfil": CATEGORICAS,
        "faltantes_total": int(faltantes.sum()),
        "duplicados": duplicados,
        "assimetria_maxima_abs": round(float(assimetria.abs().max()), 3),
        "correlacao_media_abs_entre_numericas": round(float(corr.mean()), 4),
        "correlacao_maxima_abs_entre_numericas": round(float(corr.max()), 4),
        "preferencia_compra_pct": {k: round(float(v), 2)
                                   for k, v in pref.items()},
        "criterio_escolha_k": "maior silhouette médio (amostra de 5.000, "
                              "seed 42) entre k=2..8; inércia reportada",
        "k_escolhido": k_escolhido,
        "silhouette_k_escolhido": float(escolha_k.loc[
            escolha_k["k"] == k_escolhido, "silhouette_amostra_5000"].iloc[0]),
        "seed": SEED,
        "estabilidade_ari_vs_outras_seeds": linhas_estab,
        "grupos": resumo.to_dict("records"),
        "aviso": "Silhouette próximo de zero e ARI próximo de zero indicam "
                 "ausência de estrutura natural de grupos nesta base; os "
                 "grupos são uma partição mecânica, não personas validadas. "
                 "Fonte e moeda da base não documentadas.",
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metricas, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

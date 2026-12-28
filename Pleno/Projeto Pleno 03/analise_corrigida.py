"""
Benchmarking de preços: custo da cesta de café da manhã entre cidades.

Uso (a partir da raiz do repositório):
    python "Pleno/Projeto Pleno 03/analise_corrigida.py"

Lê data/raw/breakfast_basket.csv e grava tabelas em resultados/ e
figuras SVG em figures/ (dentro desta pasta do projeto).

IMPORTANTE — o que este projeto NÃO é: não é market basket analysis.
Não há transações, clientes nem quantidades vendidas na base, portanto
não existem regras de associação (Apriori/FP-Growth), suporte, confiança
ou lift para calcular. O que a base permite é comparar o PREÇO de uma
cesta fixa de alimentos entre cidades, regiões e meses.

Definição da cesta (verificada numericamente neste script):
Breakfast_Basket_USD = preço de leite (1 L) + pão branco (500 g) +
ovos (12) + arroz branco (1 kg), em US$, naquela cidade-mês.
Os outros 10 itens são monitorados na base, mas NÃO entram nesse total.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["svg.fonttype"] = "none"  # texto de verdade no SVG

PROJETO = Path(__file__).resolve().parent
REPO = PROJETO.parents[1]
DADOS = REPO / "data" / "raw" / "breakfast_basket.csv"
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"

ITENS_CESTA = ["Milk_1L", "Bread_500g", "Eggs_12", "Rice_1kg"]
NOMES = {
    "Milk_1L": "Leite (1 L)", "Bread_500g": "Pão branco (500 g)",
    "Eggs_12": "Ovos (12)", "Rice_1kg": "Arroz branco (1 kg)",
    "Cheese_1kg": "Queijo local (1 kg)", "Chicken_1kg": "Frango (1 kg)",
    "Beef_1kg": "Carne bovina (1 kg)", "Apples_1kg": "Maçã (1 kg)",
    "Bananas_1kg": "Banana (1 kg)", "Oranges_1kg": "Laranja (1 kg)",
    "Tomatoes_1kg": "Tomate (1 kg)", "Potatoes_1kg": "Batata (1 kg)",
    "Onions_1kg": "Cebola (1 kg)", "Lettuce_1hd": "Alface (1 pé)",
}


def main() -> None:
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)

    df = pd.read_csv(DADOS, encoding="utf-8-sig")
    assert df["Price_USD"].gt(0).all(), "preço não positivo encontrado"

    # Painel cidade-mês: uma linha por cidade e mês (a cesta se repete
    # nas 14 linhas de itens; contar linhas inflaria tudo).
    painel = (df.groupby(["City", "Country", "Region", "Continent", "Month"],
                         as_index=False)["Breakfast_Basket_USD"].first()
              .rename(columns={"Breakfast_Basket_USD": "cesta_usd"}))
    precos = df.pivot_table(index=["City", "Country", "Month"],
                            columns="Item_Key", values="Price_USD")

    # Verificação da definição da cesta, em vez de presumir.
    soma_cesta = precos[ITENS_CESTA].sum(axis=1)
    cesta_ref = df.groupby(["City", "Country", "Month"])[
        "Breakfast_Basket_USD"].first()
    erro_max = float((soma_cesta - cesta_ref).abs().max())

    # --- Estatísticas gerais da cesta (unidade: cidade-mês) -----------------
    cesta = painel["cesta_usd"]
    # --- Ranking de cidades: média dos 6 meses ------------------------------
    ranking = (painel.groupby(["City", "Country", "Region", "Continent"])
               .agg(cesta_media_usd=("cesta_usd", "mean"),
                    cesta_min_usd=("cesta_usd", "min"),
                    cesta_max_usd=("cesta_usd", "max"),
                    desvio_entre_meses=("cesta_usd", "std"),
                    meses=("cesta_usd", "size"))
               .reset_index()
               .sort_values("cesta_media_usd", ascending=False))
    ranking["indice_vs_media_global_100"] = (
        100 * ranking["cesta_media_usd"] / cesta.mean()).round(1)
    ranking.round(3).to_csv(RESULTADOS / "ranking_cidades.csv", index=False)

    # --- Custo médio por continente e região ---------------------------------
    # Painel balanceado (toda cidade tem os 6 meses): média sobre
    # cidade-meses equivale a dar o mesmo peso a cada cidade.
    blocos = []
    for nivel in ["Continent", "Region"]:
        agg = (painel.groupby(nivel)
               .agg(cesta_media_usd=("cesta_usd", "mean"),
                    cesta_mediana_usd=("cesta_usd", "median"),
                    cesta_min_usd=("cesta_usd", "min"),
                    cesta_max_usd=("cesta_usd", "max"))
               .reset_index().rename(columns={nivel: "grupo"}))
        agg.insert(0, "nivel", "continente" if nivel == "Continent" else "região")
        agg["cidades"] = (painel.groupby(nivel)["City"].nunique()
                          .reindex(agg["grupo"]).values)
        blocos.append(agg)
    regioes = pd.concat(blocos, ignore_index=True)
    regioes.round(3).to_csv(RESULTADOS / "custo_por_regiao_continente.csv",
                            index=False)

    # --- Peso de cada item -----------------------------------------------------
    # Peso na cesta oficial (4 itens) e, para os 14 itens monitorados,
    # peso na soma dos 14 preços. Média das participações cidade-mês.
    total14 = precos.sum(axis=1)
    meta = (df.drop_duplicates("Item_Key")
            .set_index("Item_Key")[["Item", "Item_Category", "Quantity", "Unit"]])
    pesos = []
    for item in precos.columns:
        pesos.append({
            "item_key": item,
            "item": NOMES[item],
            "item_original": meta.loc[item, "Item"],
            "categoria": meta.loc[item, "Item_Category"],
            "quantidade_embalagem": meta.loc[item, "Quantity"],
            "unidade": meta.loc[item, "Unit"],
            "preco_medio_usd": round(float(precos[item].mean()), 3),
            "preco_mediano_usd": round(float(precos[item].median()), 3),
            "entra_na_cesta_oficial": item in ITENS_CESTA,
            "peso_medio_pct_na_cesta_4_itens": (
                round(float((100 * precos[item] / soma_cesta).mean()), 2)
                if item in ITENS_CESTA else None),
            "peso_medio_pct_na_soma_14_itens": round(
                float((100 * precos[item] / total14).mean()), 2),
        })
    pesos = pd.DataFrame(pesos).sort_values("preco_medio_usd", ascending=False)
    pesos.to_csv(RESULTADOS / "peso_itens_cesta.csv", index=False)

    # --- Correlação de PREÇOS entre itens (cidade-mês nas linhas) ------------
    # Interpretação correta: mede "cidade cara é cara em vários itens"
    # (renda, câmbio, custo local). NÃO mede compra conjunta nem demanda.
    corr = precos.corr(method="pearson")
    corr.round(3).to_csv(RESULTADOS / "correlacao_precos.csv")

    # --- Evolução mensal da cesta média ---------------------------------------
    evolucao = (painel.groupby("Month")
                .agg(cesta_media_usd=("cesta_usd", "mean"),
                     cesta_mediana_usd=("cesta_usd", "median"),
                     cidades=("cesta_usd", "size"))
                .reset_index().sort_values("Month"))
    evolucao["variacao_vs_mes_anterior_pct"] = (
        evolucao["cesta_media_usd"].pct_change() * 100).round(2)
    evolucao.round(3).to_csv(RESULTADOS / "evolucao_mensal.csv", index=False)
    var_periodo = float(100 * (evolucao["cesta_media_usd"].iloc[-1]
                               / evolucao["cesta_media_usd"].iloc[0] - 1))

    # --- Figuras SVG ------------------------------------------------------------
    top = ranking.head(10).iloc[::-1]
    bottom = ranking.tail(10).iloc[::-1]
    fig, eixos = plt.subplots(1, 2, figsize=(10, 4.2), sharex=True)
    for eixo, dados, titulo in [
            (eixos[0], bottom, "10 cidades mais baratas"),
            (eixos[1], top, "10 cidades mais caras")]:
        eixo.barh(dados["City"] + " (" + dados["Country"] + ")",
                  dados["cesta_media_usd"], color="tab:green"
                  if titulo.startswith("10 cidades mais baratas") else "tab:red")
        eixo.axvline(cesta.mean(), color="gray", linestyle="--", linewidth=1)
        eixo.set_title(titulo, fontsize=10)
        eixo.set_xlabel("Cesta média dos 6 meses (US$)")
    fig.suptitle("Custo da cesta (leite+pão+ovos+arroz) por cidade — "
                 "linha tracejada: média global")
    fig.tight_layout()
    fig.savefig(FIGURAS / "ranking_cidades.svg")
    plt.close(fig)

    fig, eixo = plt.subplots(figsize=(7.5, 3.8))
    eixo.plot(evolucao["Month"], evolucao["cesta_media_usd"], marker="o",
              label="Média das 122 cidades")
    eixo.plot(evolucao["Month"], evolucao["cesta_mediana_usd"], marker="s",
              label="Mediana das 122 cidades")
    eixo.set_ylabel("Cesta (US$)")
    eixo.set_title("Evolução mensal da cesta média (out/2025–mar/2026)")
    eixo.grid(alpha=0.3)
    eixo.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURAS / "evolucao_mensal.svg")
    plt.close(fig)

    cesta4 = pesos[pesos["entra_na_cesta_oficial"]].sort_values(
        "peso_medio_pct_na_cesta_4_itens")
    fig, eixo = plt.subplots(figsize=(7.5, 3.6))
    eixo.barh(cesta4["item"], cesta4["peso_medio_pct_na_cesta_4_itens"],
              color="tab:blue")
    eixo.set_xlabel("Peso médio na cesta de 4 itens (%)")
    eixo.set_title("Do que a cesta é feita: peso médio de cada item")
    fig.tight_layout()
    fig.savefig(FIGURAS / "peso_itens_cesta.svg")
    plt.close(fig)

    cont = regioes[regioes["nivel"] == "continente"].sort_values(
        "cesta_media_usd")
    fig, eixo = plt.subplots(figsize=(7.5, 3.8))
    eixo.barh(cont["grupo"], cont["cesta_media_usd"], color="tab:purple")
    eixo.set_xlabel("Cesta média (US$, média de cidade-meses)")
    eixo.set_title("Custo médio da cesta por continente")
    fig.tight_layout()
    fig.savefig(FIGURAS / "custo_por_continente.svg")
    plt.close(fig)

    ordem = list(corr.columns)
    fig, eixo = plt.subplots(figsize=(8.5, 7))
    imagem = eixo.imshow(corr.loc[ordem, ordem], vmin=-1, vmax=1,
                         cmap="RdBu_r")
    eixo.set_xticks(range(len(ordem)), [NOMES[i] for i in ordem],
                    rotation=45, ha="left", fontsize=8)
    eixo.set_yticks(range(len(ordem)), [NOMES[i] for i in ordem], fontsize=8)
    for i in range(len(ordem)):
        for j in range(len(ordem)):
            eixo.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center",
                      va="center", fontsize=7)
    eixo.set_title("Correlação de PREÇOS entre itens (cidade-mês)\n"
                   "Cidade cara tende a ser cara em tudo — não é compra conjunta",
                   fontsize=10)
    fig.colorbar(imagem, shrink=0.8, label="Correlação de Pearson")
    fig.tight_layout()
    fig.savefig(FIGURAS / "correlacao_precos.svg")
    plt.close(fig)

    # --- Métricas consolidadas ---------------------------------------------------
    mais_cara, mais_barata = ranking.iloc[0], ranking.iloc[-1]
    metricas = {
        "registros": int(len(df)),
        "cidades": int(df["City"].nunique()),
        "paises": int(df["Country"].nunique()),
        "meses": sorted(df["Month"].unique().tolist()),
        "itens_monitorados": int(df["Item_Key"].nunique()),
        "cidade_meses": int(len(painel)),
        "definicao_cesta_verificada": "Breakfast_Basket_USD = Milk_1L + "
                                      "Bread_500g + Eggs_12 + Rice_1kg",
        "erro_maximo_definicao_cesta_usd": erro_max,
        "cesta_media_usd": round(float(cesta.mean()), 2),
        "cesta_mediana_usd": round(float(cesta.median()), 2),
        "cesta_min_usd": round(float(cesta.min()), 2),
        "cesta_max_usd": round(float(cesta.max()), 2),
        "razao_max_min_cidade_mes": round(float(cesta.max() / cesta.min()), 2),
        "cidade_mais_cara_media_periodo": {
            "cidade": mais_cara["City"], "pais": mais_cara["Country"],
            "cesta_media_usd": round(float(mais_cara["cesta_media_usd"]), 2)},
        "cidade_mais_barata_media_periodo": {
            "cidade": mais_barata["City"], "pais": mais_barata["Country"],
            "cesta_media_usd": round(float(mais_barata["cesta_media_usd"]), 2)},
        "razao_mais_cara_mais_barata_media": round(
            float(mais_cara["cesta_media_usd"]
                  / mais_barata["cesta_media_usd"]), 2),
        "variacao_cesta_media_primeiro_ultimo_mes_pct": round(var_periodo, 2),
        "correlacoes_preco_destaque": {
            "leite_x_pao": round(float(corr.loc["Milk_1L", "Bread_500g"]), 3),
            "pao_x_ovos": round(float(corr.loc["Bread_500g", "Eggs_12"]), 3),
            "leite_x_ovos": round(float(corr.loc["Milk_1L", "Eggs_12"]), 3),
            "leite_x_banana": round(float(corr.loc["Milk_1L", "Bananas_1kg"]), 3),
        },
        "fonte_nas_urls": "numbeo.com (URL por cidade em Source_URL)",
        "aviso": "Sem transações não há market basket/Apriori; correlação "
                 "de preços entre cidades não prova compra conjunta, "
                 "demanda, elasticidade ou margem.",
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metricas, ensure_ascii=False, indent=2))
    print("\nEvolução mensal:\n", evolucao.to_string(index=False))
    print("\nRegiões/continentes:\n", regioes.to_string(index=False))
    print("\nPesos:\n", pesos.to_string(index=False))


if __name__ == "__main__":
    main()

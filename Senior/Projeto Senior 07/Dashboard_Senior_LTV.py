"""Dashboard do projeto LTV — camada visual da SIMULAÇÃO DIDÁTICA.

Este dashboard NÃO lê o BigQuery nem o TheLook. Ele lê os arquivos que
``analise_corrigida.py`` gera em ``resultados/`` a partir de dados
sintéticos com seed fixa, só para demonstrar o vazamento do desenho antigo
e a correção por janelas separadas (observação 90d -> alvo 180d).

A versão anterior deste arquivo usava números mockados digitados no código
(LTV por canal, churn, drivers, forecast aleatório) que brigavam com o
relatório. Tudo isso foi removido: aqui só aparece número que existe em
``resultados/metricas.json`` / CSVs, sempre rotulado como simulação.

Uso:
    python analise_corrigida.py        # gera resultados/ primeiro
    streamlit run Dashboard_Senior_LTV.py
"""

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_DIR = Path(__file__).resolve().parent
RESULTADOS = PROJECT_DIR / "resultados"

st.set_page_config(page_title="LTV — simulação didática", layout="wide")
st.title("LTV com janelas separadas — simulação didática")
st.warning(
    "Dados sintéticos gerados por `analise_corrigida.py` (seed 42). "
    "Isto NÃO é resultado do TheLook, de clientes reais, nem de churn. "
    "O SQL para o resultado real está em `Queries_SQL_Senior.md` e ainda "
    "precisa ser executado no BigQuery com a avaliação salva."
)

metricas_path = RESULTADOS / "metricas.json"
if not metricas_path.exists():
    st.error("`resultados/metricas.json` não existe. "
             "Rode `python analise_corrigida.py` antes.")
    st.stop()

metricas = json.loads(metricas_path.read_text(encoding="utf-8"))
modelos = metricas["modelos"]
dados = metricas["dados"]

col1, col2, col3 = st.columns(3)
col1.metric("R² com vazamento (desenho antigo)",
            f"{modelos['com_vazamento']['r2']:.2f}",
            help="Prevê a receita do período com pedidos/ticket do mesmo "
                 "período: R² inflado, inútil para decisão.")
col2.metric("R² correto (90d -> 180d)",
            f"{modelos['correto_janelas_separadas']['r2']:.2f}",
            help="Só primeiros 90 dias preveem os 180 seguintes, "
                 "teste temporal por cohort.")
col3.metric("Captura nos top 10% previstos",
            f"{modelos['correto_janelas_separadas']['captura_receita_futura_top10pct_previsto_pct']:.1f}%",
            help="Fatia da receita futura real concentrada nos 10% que o "
                 "modelo aponta. Aleatório seria 10%.")

st.caption(
    f"Clientes sintéticos: {dados['n_clientes']} "
    f"(treino {dados['n_treino_cohorts_0_a_7']}, "
    f"teste {dados['n_teste_cohorts_8_a_11']}); "
    f"receita futura zero em "
    f"{dados['share_clientes_receita_futura_zero_pct']:.1f}% dos clientes. "
    "Unidade monetária sintética, sem moeda real."
)

comparacao = pd.read_csv(RESULTADOS / "comparacao_modelos.csv")
st.subheader("Comparação de modelos (teste temporal)")
st.dataframe(comparacao, use_container_width=True)
st.caption("MAE do modelo com vazamento não é comparável ao do correto: "
           "os alvos diferem (período inteiro vs 180 dias futuros). "
           "Compare o R² e, principalmente, o desenho.")

decis = pd.read_csv(RESULTADOS / "decis_modelo_correto.csv")
st.subheader("Receita futura real por decil previsto (modelo correto)")
fig = px.bar(decis, x="decil_previsto",
             y="share_receita_futura_real_pct",
             labels={"decil_previsto": "Decil previsto (1 = maior LTV)",
                     "share_receita_futura_real_pct":
                         "% da receita futura real"})
fig.add_hline(y=10, line_dash="dash",
              annotation_text="10% = sorteio aleatório")
st.plotly_chart(fig, use_container_width=True)

st.subheader("O que este dashboard não mostra")
st.markdown(
    "- LTV por canal, CAC ou economia: sem rodar o SQL no TheLook e salvar "
    "a avaliação, qualquer número seria inventado.\n"
    "- Churn: não é modelado neste projeto.\n"
    "- Forecast de receita: previsão de LTV por cliente não é forecast "
    "financeiro da empresa."
)

"""LTV: demonstração local do vazamento e da correção por janelas separadas.

SIMULAÇÃO DIDÁTICA — leia antes de citar qualquer número
---------------------------------------------------------
Não há acesso ao BigQuery nem dados do TheLook neste repositório. Por isso
este script gera dados SINTÉTICOS com seed fixa, no próprio código, só para
demonstrar o problema metodológico do projeto original e a correção:

* Modelo COM VAZAMENTO (o desenho antigo): prevê a receita total do período
  inteiro usando nº de pedidos e ticket médio do MESMO período. Como
  receita ≈ pedidos × ticket, o R² fica artificialmente alto — ele está
  "prevendo" o passado com peças do próprio passado.
* Modelo CORRETO: usa só os primeiros 90 dias do cliente (janela de
  observação) para prever a receita dos 180 dias seguintes (janela alvo),
  sem nenhuma variável do futuro. É esse desenho que está em
  ``Queries_SQL_Senior.md`` para rodar no TheLook/BigQuery.
* Baseline: prever a média de receita futura do treino para todo mundo.

Divisão treino/teste é temporal, por cohort (mês da primeira compra):
cohorts 0–7 treinam, 8–11 testam. Nada aqui é resultado do TheLook, de
cliente real ou de churn (churn não é modelado neste projeto).

Uso a partir da raiz do repositório:
    <python> "Senior/Projeto Senior 07/analise_corrigida.py"
Saídas: resultados/metricas.json, resultados/comparacao_modelos.csv,
resultados/decis_modelo_correto.csv, figures/*.svg
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parent
RESULTADOS = PROJECT_DIR / "resultados"
FIGURES = PROJECT_DIR / "figures"
SEED = 42
N_CLIENTES = 6000
CANAIS = ["busca_organica", "ads_social", "ads_busca", "email"]


def gerar_clientes_sinteticos() -> pd.DataFrame:
    """Clientes sintéticos com qualidade latente persistente.

    A qualidade latente (não observável) empurra pedidos/ticket na janela de
    observação E na janela futura — é isso que um modelo correto consegue
    captar parcialmente. O resto é ruído e clientes que somem (receita
    futura zero), como num e-commerce de verdade.
    """
    rng = np.random.default_rng(SEED)
    n = N_CLIENTES
    cohort_mes = rng.integers(0, 12, n)                 # mês da 1ª compra
    canal_idx = rng.choice(4, n, p=[0.30, 0.30, 0.25, 0.15])
    efeito_canal = np.array([0.12, -0.08, 0.0, 0.04])[canal_idx]
    idade = rng.normal(38, 12, n).clip(18, 80)
    latente = rng.normal(0, 0.65, n) + efeito_canal

    # Janela de observação: primeiros 90 dias
    pedidos_obs = rng.poisson(np.exp(0.15 + 0.8 * latente))
    ticket_obs = np.exp(rng.normal(4.35 + 0.3 * latente, 0.4, n))
    receita_obs = pedidos_obs * ticket_obs * np.exp(rng.normal(0, 0.05, n))
    categorias_obs = np.minimum(pedidos_obs,
                                rng.poisson(1 + np.exp(0.3 * latente)))
    recencia_obs = np.where(pedidos_obs > 0, rng.integers(0, 90, n), 90)

    # Janela alvo: 180 dias seguintes (nada daqui pode virar variável)
    ativo_futuro = rng.random(n) < 1 / (1 + np.exp(-(0.7 + 1.6 * latente)))
    pedidos_fut = rng.poisson(np.exp(0.5 + 1.1 * latente) * ativo_futuro)
    receita_fut = (pedidos_fut
                   * np.exp(rng.normal(4.35 + 0.3 * latente, 0.4, n))
                   * np.exp(rng.normal(0, 0.05, n)))

    pedidos_total = pedidos_obs + pedidos_fut
    receita_total = receita_obs + receita_fut
    return pd.DataFrame({
        "cohort_mes": cohort_mes,
        "canal": [CANAIS[i] for i in canal_idx],
        "idade": idade,
        # observação (permitido no modelo correto)
        "pedidos_obs_90d": pedidos_obs,
        "receita_obs_90d": receita_obs,
        "ticket_obs_90d": np.where(pedidos_obs > 0,
                                   receita_obs / np.maximum(pedidos_obs, 1), 0),
        "categorias_obs_90d": categorias_obs,
        "recencia_obs_dias": recencia_obs,
        # alvo correto
        "receita_futura_180d": receita_fut,
        # período inteiro (só o modelo com vazamento usa)
        "pedidos_periodo_inteiro": pedidos_total,
        "ticket_periodo_inteiro": np.where(
            pedidos_total > 0, receita_total / np.maximum(pedidos_total, 1), 0),
        "receita_periodo_inteiro": receita_total,
    })


def metricas(y: np.ndarray, pred: np.ndarray) -> dict:
    return {
        "mae": round(float(mean_absolute_error(y, pred)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y, pred))), 2),
        "r2": round(float(r2_score(y, pred)), 4),
    }


def main() -> None:
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    df = gerar_clientes_sinteticos()
    treino = df.cohort_mes <= 7
    teste = ~treino
    canais = pd.get_dummies(df.canal, prefix="canal", dtype=float)

    # --- Modelo com vazamento (desenho antigo) ---
    X_vaz = pd.concat([df[["idade", "pedidos_periodo_inteiro",
                           "ticket_periodo_inteiro", "categorias_obs_90d"]],
                       canais], axis=1)
    y_vaz = df.receita_periodo_inteiro.to_numpy()
    modelo_vaz = LinearRegression().fit(X_vaz[treino], y_vaz[treino])
    pred_vaz = modelo_vaz.predict(X_vaz[teste])
    m_vaz = metricas(y_vaz[teste], pred_vaz)

    # --- Modelo correto (janelas separadas) ---
    X_ok = pd.concat([df[["idade", "pedidos_obs_90d", "receita_obs_90d",
                          "ticket_obs_90d", "categorias_obs_90d",
                          "recencia_obs_dias"]], canais], axis=1)
    y_ok = df.receita_futura_180d.to_numpy()
    modelo_ok = LinearRegression().fit(X_ok[treino], y_ok[treino])
    pred_ok = np.clip(modelo_ok.predict(X_ok[teste]), 0, None)
    m_ok = metricas(y_ok[teste], pred_ok)

    # --- Baseline: média do treino para todos ---
    pred_base = np.full(int(teste.sum()), y_ok[treino].mean())
    m_base = metricas(y_ok[teste], pred_base)

    # --- Decis do modelo correto no teste: quanto da receita futura real
    # está nos 10% que o modelo aponta como melhores (métrica de decisão) ---
    ordem = np.argsort(-pred_ok)
    y_teste = y_ok[teste]
    decis = []
    for d in range(10):
        fatia = ordem[d * len(ordem) // 10:(d + 1) * len(ordem) // 10]
        decis.append({
            "decil_previsto": d + 1,
            "clientes": int(len(fatia)),
            "receita_futura_media_real": round(float(y_teste[fatia].mean()), 2),
            "share_receita_futura_real_pct":
                round(float(100 * y_teste[fatia].sum() / y_teste.sum()), 2),
        })
    decis_df = pd.DataFrame(decis)
    decis_df.to_csv(RESULTADOS / "decis_modelo_correto.csv", index=False)
    captura_top10 = float(decis_df.iloc[0].share_receita_futura_real_pct)

    comparacao = pd.DataFrame([
        {"modelo": "com_vazamento_periodo_inteiro",
         "alvo": "receita do período inteiro",
         "variaveis": "pedidos e ticket do mesmo período do alvo",
         **m_vaz},
        {"modelo": "correto_janelas_separadas",
         "alvo": "receita dos 180 dias seguintes",
         "variaveis": "só primeiros 90 dias + perfil",
         **m_ok},
        {"modelo": "baseline_media_treino",
         "alvo": "receita dos 180 dias seguintes",
         "variaveis": "nenhuma",
         **m_base},
    ])
    comparacao.to_csv(RESULTADOS / "comparacao_modelos.csv", index=False)

    # --- Figuras SVG ---
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    rotulos = ["Com vazamento\n(prevê o passado)", "Correto\n(90d → 180d)",
               "Baseline\n(média)"]
    valores = [m_vaz["r2"], m_ok["r2"], m_base["r2"]]
    ax.bar(rotulos, valores, color=["#b03a2e", "#33546d", "#95a5a6"])
    for i, v in enumerate(valores):
        ax.text(i, v + 0.02, f"R²={v:.2f}", ha="center", fontsize=10)
    ax.set_ylim(min(0, min(valores)) - 0.05, 1.05)
    ax.set_ylabel("R² no teste temporal (cohorts 8–11)")
    ax.set_title("SIMULAÇÃO DIDÁTICA (dados sintéticos, seed 42)\n"
                 "Vazamento infla o R²; o modelo honesto acerta menos — e é o único utilizável",
                 fontsize=10)
    fig.savefig(FIGURES / "r2_vazamento_vs_correto.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.bar(decis_df.decil_previsto,
           decis_df.share_receita_futura_real_pct, color="#33546d")
    ax.axhline(10, color="#b03a2e", linestyle="--",
               label="10% = sorteio aleatório")
    ax.set_xlabel("Decil previsto pelo modelo correto (1 = maior LTV previsto)")
    ax.set_ylabel("% da receita futura real do teste")
    ax.set_title("SIMULAÇÃO DIDÁTICA: receita futura real por decil previsto",
                 fontsize=10)
    ax.legend()
    fig.savefig(FIGURES / "decis_modelo_correto.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)

    saida = {
        "aviso": "SIMULAÇÃO DIDÁTICA com dados sintéticos gerados neste "
                 "script (seed 42). NÃO são resultados do TheLook, de "
                 "clientes reais, nem de churn.",
        "projeto": "LTV com janelas separadas (observação 90d -> alvo 180d)",
        "posicionamento": "Lucas: júnior em dados, 5+ anos de "
                          "administração/finanças/auditoria.",
        "dados": {
            "origem": "sintéticos, gerados em analise_corrigida.py",
            "seed": SEED,
            "n_clientes": int(len(df)),
            "n_treino_cohorts_0_a_7": int(treino.sum()),
            "n_teste_cohorts_8_a_11": int(teste.sum()),
            "receita_futura_media": round(float(df.receita_futura_180d.mean()), 2),
            "share_clientes_receita_futura_zero_pct":
                round(float(100 * (df.receita_futura_180d == 0).mean()), 2),
            "unidade": "unidade monetária sintética (sem moeda real)",
        },
        "modelos": {
            "com_vazamento": {
                "desenho": "prevê receita do período inteiro com pedidos e "
                           "ticket médio do mesmo período (desenho antigo)",
                **m_vaz,
            },
            "correto_janelas_separadas": {
                "desenho": "primeiros 90 dias -> receita dos 180 dias seguintes",
                **m_ok,
                "captura_receita_futura_top10pct_previsto_pct": captura_top10,
                "captura_esperada_aleatoria_pct": 10.0,
            },
            "baseline_media_treino": m_base,
        },
        "leitura": (
            "O R² alto do modelo com vazamento é ilusão: pedidos × ticket "
            "reconstrói a própria receita. O modelo correto tem R² bem "
            "menor, mas ordena clientes melhor que o acaso (top 10% "
            "previsto concentra fatia desproporcional da receita futura) "
            "e é o único que pode orientar decisão. MAE dos dois modelos "
            "não é diretamente comparável porque os alvos diferem "
            "(período inteiro vs 180 dias futuros)."
        ),
        "numeros_removidos_dos_relatorios_antigos": [
            "5% dos clientes = 40% da receita dos próximos 12 meses "
            "(sem cálculo; o modelo antigo nem previa futuro)",
            "LTV 15% maior em busca orgânica vs +81% implícito no dashboard "
            "mockado (5800 vs 3200): números brigando, nenhum com lastro",
            "Economia de R$ 45 mil/mês de CAC e +12% de receita "
            "(cenários sem premissas)",
            "Alocação 20% mais eficiente (sem conta)",
            "Categorias no primeiro mês como principal preditor "
            "(sem importância de variáveis salva; query nem isolava 1º mês)",
            "Churn/propensão de evasão e drivers de churn do dashboard "
            "(nenhum modelo ou definição de churn existia)",
            "Forecast de 90 dias do dashboard (passeio aleatório, não modelo)",
        ],
        "o_que_falta_para_resultado_real":
            "Rodar Queries_SQL_Senior.md no BigQuery sobre o TheLook, "
            "salvar ML.EVALUATE do teste temporal e a tabela de decis; "
            "só então afirmar qualquer número de LTV/CAC.",
        "arquivos": {
            "tabelas_csv": ["comparacao_modelos.csv",
                            "decis_modelo_correto.csv"],
            "figuras_svg": ["r2_vazamento_vs_correto.svg",
                            "decis_modelo_correto.svg"],
        },
    }
    destino = RESULTADOS / "metricas.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    print("SIMULAÇÃO DIDÁTICA (sintético, seed 42) — não é TheLook")
    print(comparacao.to_string(index=False))
    print(f"captura top 10% previsto: {captura_top10:.2f}% da receita futura")
    print(f"métricas: {destino}")


if __name__ == "__main__":
    main()

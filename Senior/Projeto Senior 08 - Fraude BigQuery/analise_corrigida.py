"""Diagnóstico de fraude PaySim — versão corrigida e honesta.

O que este script faz
---------------------
1. Sem a base PaySim (situação atual do repositório): NÃO inventa resultado.
   Executa as consultas DuckDB apenas sobre uma fixture sintética minúscula
   (12 linhas inventadas aqui, só para validar sintaxe e lógica das queries)
   e grava ``resultados/metricas.json`` deixando explícito que nenhum número
   de resultado do PaySim pode ser reproduzido sem a base, com a lista dos
   números removidos dos relatórios antigos.
2. Com a base: ``python analise_corrigida.py --csv caminho/paysim.csv``
   roda as mesmas consultas (DuckDB local) sobre o CSV informado e salva
   tabelas CSV em ``resultados/``, figuras SVG em ``figures/`` e métricas
   reais (na unidade monetária da simulação) em ``resultados/metricas.json``.

Isto é diagnóstico descritivo, não detector em tempo real. As consultas
equivalentes para BigQuery estão em ``src/BigQuery_Analysis.sql``; as de
DuckDB, em ``src/queries_duckdb.sql`` (espelhadas no dicionário abaixo).

Uso a partir da raiz do repositório:
    <python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py"
    <python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py" --csv paysim.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parent
RESULTADOS = PROJECT_DIR / "resultados"
FIGURES = PROJECT_DIR / "figures"

COLUNAS_ESPERADAS = [
    "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
    "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud",
    "isFlaggedFraud",
]

VIEW_SQL = """
CREATE OR REPLACE VIEW vw_transactions_enriched AS
SELECT
  step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig,
  nameDest, oldbalanceDest, newbalanceDest, isFraud, isFlaggedFraud,
  CAST(FLOOR((step - 1) / 24.0) + 1 AS INTEGER) AS dia_simulado,
  CAST(MOD(step - 1, 24) AS INTEGER) AS hora_do_dia,
  CASE
    WHEN type IN ('CASH_OUT', 'TRANSFER') THEN 'OUT'
    WHEN type = 'CASH_IN' THEN 'IN'
    ELSE 'INTERNAL'
  END AS flow_direction
FROM transactions
"""

QUERIES: dict[str, str] = {
    "pilar1_fluxo_diario": """
        SELECT dia_simulado, flow_direction, COUNT(*) AS qtd_transacoes,
               SUM(amount) AS volume_unidade_simulacao
        FROM vw_transactions_enriched
        GROUP BY dia_simulado, flow_direction
        ORDER BY dia_simulado, flow_direction
    """,
    "pilar2_origens_maior_volume": """
        SELECT nameOrig, COUNT(*) AS frequencia_transacoes,
               SUM(amount) AS volume_total_unidade_simulacao,
               ROUND(AVG(amount), 2) AS ticket_medio,
               SUM(isFraud) AS qtd_fraudes_rotuladas
        FROM vw_transactions_enriched
        GROUP BY nameOrig
        ORDER BY volume_total_unidade_simulacao DESC
        LIMIT 10
    """,
    "pilar3_share_por_tipo": """
        SELECT type, COUNT(*) AS qtd_transacoes,
               SUM(amount) AS volume_unidade_simulacao,
               ROUND(100.0 * SUM(amount) / SUM(SUM(amount)) OVER (), 2)
                 AS share_volume_pct,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)
                 AS share_transacoes_pct
        FROM vw_transactions_enriched
        GROUP BY type
        ORDER BY volume_unidade_simulacao DESC
    """,
    "pilar4_volume_por_hora": """
        SELECT hora_do_dia, COUNT(*) AS total_transacoes,
               ROUND(SUM(amount), 2) AS volume_unidade_simulacao,
               SUM(isFraud) AS qtd_fraudes_rotuladas
        FROM vw_transactions_enriched
        GROUP BY hora_do_dia
        ORDER BY hora_do_dia
    """,
    "pilar5_fraude_por_tipo": """
        SELECT type, COUNT(*) AS qtd_transacoes,
               SUM(isFraud) AS qtd_fraudes_rotuladas,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
                 AS valor_fraude_unidade_simulacao,
               ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct,
               ROUND(100.0 * SUM(isFraud)
                     / NULLIF(SUM(SUM(isFraud)) OVER (), 0), 2)
                 AS share_das_fraudes_pct
        FROM vw_transactions_enriched
        GROUP BY type
        ORDER BY valor_fraude_unidade_simulacao DESC
    """,
    "pilar6_padrao_valor_sobre_saldo": """
        WITH faixas AS (
          SELECT type, amount, isFraud,
            CASE
              WHEN oldbalanceOrg <= 0 THEN 'saldo_origem_zero_ou_negativo'
              WHEN amount / oldbalanceOrg >= 0.99 THEN 'valor_>=99%_do_saldo'
              WHEN amount / oldbalanceOrg >= 0.95 THEN 'valor_95-99%_do_saldo'
              WHEN amount / oldbalanceOrg >= 0.50 THEN 'valor_50-95%_do_saldo'
              ELSE 'valor_<50%_do_saldo'
            END AS faixa_valor_sobre_saldo
          FROM vw_transactions_enriched
        )
        SELECT type, faixa_valor_sobre_saldo, COUNT(*) AS qtd_transacoes,
               SUM(isFraud) AS qtd_fraudes_rotuladas,
               COUNT(*) - SUM(isFraud) AS falsos_positivos_se_bloquear,
               ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_na_faixa_pct,
               ROUND(100.0 * SUM(isFraud) / NULLIF(
                 SUM(SUM(isFraud)) OVER (PARTITION BY type), 0), 2)
                 AS share_fraudes_do_tipo_capturadas_pct,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
                 AS valor_fraude_unidade_simulacao
        FROM faixas
        GROUP BY type, faixa_valor_sobre_saldo
        ORDER BY type, taxa_fraude_na_faixa_pct DESC
    """,
    "pilar7_avaliacao_isflaggedfraud": """
        WITH matriz AS (
          SELECT
            SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1
                     THEN 1 ELSE 0 END) AS tp,
            SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0
                     THEN 1 ELSE 0 END) AS fp,
            SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1
                     THEN 1 ELSE 0 END) AS fn,
            SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0
                     THEN 1 ELSE 0 END) AS tn,
            SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1
                     THEN amount ELSE 0 END) AS valor_fraude_sinalizado,
            SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
              AS valor_fraude_total
          FROM vw_transactions_enriched
        )
        SELECT tp, fp, fn, tn,
               ROUND(tp * 1.0 / NULLIF(tp + fp, 0), 4) AS precisao,
               ROUND(tp * 1.0 / NULLIF(tp + fn, 0), 4) AS recall,
               ROUND(2.0 * tp / NULLIF(2 * tp + fp + fn, 0), 4) AS f1,
               ROUND(tn * 1.0 / NULLIF(tn + fp, 0), 4) AS especificidade,
               valor_fraude_sinalizado, valor_fraude_total,
               ROUND(valor_fraude_sinalizado * 1.0
                     / NULLIF(valor_fraude_total, 0), 4)
                 AS share_valor_fraude_sinalizado
        FROM matriz
    """,
    "pilar7b_matriz_flagged_por_tipo": """
        SELECT type,
               SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1
                        THEN 1 ELSE 0 END) AS tp,
               SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0
                        THEN 1 ELSE 0 END) AS fp,
               SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1
                        THEN 1 ELSE 0 END) AS fn,
               SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0
                        THEN 1 ELSE 0 END) AS tn
        FROM vw_transactions_enriched
        GROUP BY type
        ORDER BY type
    """,
    "pilar8_velocidade_origem_24h": """
        WITH velocidade AS (
          SELECT isFraud,
            COUNT(*) OVER (
              PARTITION BY nameOrig ORDER BY step
              RANGE BETWEEN 24 PRECEDING AND CURRENT ROW
            ) AS n_origem_24h
          FROM vw_transactions_enriched
        )
        SELECT CASE WHEN n_origem_24h >= 5 THEN '5+'
                    ELSE CAST(n_origem_24h AS VARCHAR) END
                 AS transacoes_origem_24h,
               COUNT(*) AS qtd_transacoes,
               SUM(isFraud) AS qtd_fraudes_rotuladas,
               ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct
        FROM velocidade
        GROUP BY transacoes_origem_24h
        ORDER BY transacoes_origem_24h
    """,
    "pilar9_destinos_recorrentes_fraude": """
        WITH destinos AS (
          SELECT nameDest, COUNT(*) AS transacoes_recebidas,
                 SUM(isFraud) AS fraudes_rotuladas_recebidas,
                 SUM(amount) AS volume_recebido_unidade_simulacao
          FROM vw_transactions_enriched
          GROUP BY nameDest
          HAVING SUM(isFraud) > 0
        )
        SELECT nameDest, transacoes_recebidas, fraudes_rotuladas_recebidas,
               volume_recebido_unidade_simulacao,
               RANK() OVER (ORDER BY fraudes_rotuladas_recebidas DESC)
                 AS ranking_fraudes
        FROM destinos
        ORDER BY fraudes_rotuladas_recebidas DESC,
                 volume_recebido_unidade_simulacao DESC
        LIMIT 20
    """,
}

# Fixture SINTÉTICA de validação (12 linhas inventadas). Serve só para provar
# que as queries executam e que a matriz de confusão está certa. Nenhum número
# daqui é resultado do PaySim.
FIXTURE = [
    # step, type, amount, nameOrig, oldOrg, newOrg, nameDest, oldDest, newDest, isFraud, isFlagged
    (1, "TRANSFER", 1000.0, "C1", 1000.0, 0.0, "M1", 0.0, 1000.0, 1, 0),
    (2, "TRANSFER", 500.0, "C2", 500.0, 0.0, "M1", 1000.0, 1500.0, 1, 1),
    (3, "CASH_OUT", 200.0, "C3", 200.0, 0.0, "M2", 0.0, 200.0, 1, 0),
    (4, "TRANSFER", 100.0, "C4", 1000.0, 900.0, "C5", 0.0, 100.0, 0, 0),
    (5, "PAYMENT", 50.0, "C4", 900.0, 850.0, "M3", 0.0, 50.0, 0, 0),
    (6, "CASH_IN", 300.0, "C6", 100.0, 400.0, "C6", 100.0, 400.0, 0, 0),
    (7, "TRANSFER", 10000.0, "C7", 10000.0, 0.0, "C8", 0.0, 10000.0, 0, 1),
    (8, "CASH_OUT", 80.0, "C9", 1000.0, 920.0, "M2", 200.0, 280.0, 0, 0),
    (9, "DEBIT", 20.0, "C9", 920.0, 900.0, "M4", 0.0, 20.0, 0, 0),
    (10, "TRANSFER", 950.0, "C10", 1000.0, 50.0, "M1", 1500.0, 2450.0, 1, 0),
    (11, "CASH_OUT", 600.0, "C11", 1000.0, 400.0, "M5", 0.0, 600.0, 0, 0),
    (12, "PAYMENT", 30.0, "C12", 0.0, 0.0, "M6", 0.0, 30.0, 0, 0),
]

NUMEROS_REMOVIDOS = [
    {"afirmacao_antiga": "R$ 12 bilhões em perdas",
     "motivo": "Soma de valores fraudulentos na escala da simulação PaySim, "
               "rebatizada em reais sem conversão nem resultado salvo. "
               "Sem a base, nem a soma é reproduzível."},
    {"afirmacao_antiga": "TRANSFER 42,4% e CASH_OUT 34,5% do volume (77% juntos)",
     "motivo": "Resultado de query não salvo no repositório; não reproduzível sem a base."},
    {"afirmacao_antiga": "Pico de 640 mil transações às 18h",
     "motivo": "Resultado de query não salvo; não reproduzível sem a base."},
    {"afirmacao_antiga": "85% de probabilidade de fraude quando amount = oldbalanceOrg",
     "motivo": "Não havia query desse padrão no projeto. A query foi criada "
               "(pilar 6); o número só volta com a tabela de resultado ao lado."},
    {"afirmacao_antiga": "Redução de 40% das perdas (R$ 4,8 bilhões) com 2FA / bloqueio",
     "motivo": "Cenário sem premissas (fração barrada, falsos positivos, atrito "
               "em cliente bom). Removido, não é ROI medido."},
    {"afirmacao_antiga": "Clientes acima de R$ 90 milhões (risco HNW)",
     "motivo": "Sem resultado salvo e com moeda da simulação rebatizada."},
    {"afirmacao_antiga": "100% das fraudes em TRANSFER e CASH_OUT",
     "motivo": "Plausível e conhecido do PaySim, mas sem tabela salva neste "
               "repo; vira hipótese a confirmar com o pilar 5 ao rodar a base."},
    {"afirmacao_antiga": "Detecção de fraude / processamento em BigQuery comprovado",
     "motivo": "O projeto é diagnóstico SQL; os gráficos versionados foram "
               "gerados localmente com DuckDB e o notebook BigQuery está sem "
               "outputs. Descrição corrigida: SQL pronto para BigQuery + "
               "execução local em DuckDB."},
    {"afirmacao_antiga": "Queries cobrem window functions",
     "motivo": "Não havia nenhuma. Adicionadas de verdade: share com "
               "SUM() OVER (), velocidade com RANGE 24h, RANK de destinos."},
]


def figura_fluxo() -> Path:
    """Diagrama (sem números) do caminho diagnóstico -> decisão."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    etapas = [
        "1. Diagnóstico SQL\nonde a fraude se concentra",
        "2. Padrão testável\nvalor ≈ saldo, rajada 24h",
        "3. Regra candidata\nlimiar explícito",
        "4. Medir antes de bloquear\nprecisão, recall, falsos positivos",
        "5. Só então decidir\nbloquear, revisar ou descartar",
    ]
    fig, ax = plt.subplots(figsize=(11, 2.6))
    ax.set_xlim(0, len(etapas))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, texto in enumerate(etapas):
        ax.add_patch(plt.Rectangle((i + 0.04, 0.25), 0.92, 0.5,
                                   facecolor="#eef3f8", edgecolor="#33546d",
                                   linewidth=1.2))
        ax.text(i + 0.5, 0.5, texto, ha="center", va="center", fontsize=8.5)
        if i < len(etapas) - 1:
            ax.annotate("", xy=(i + 1.0, 0.5), xytext=(i + 0.96, 0.5),
                        arrowprops=dict(arrowstyle="->", color="#33546d"))
    ax.set_title("Fraude PaySim: diagnóstico não é detector — "
                 "a regra só nasce depois de medir falso positivo",
                 fontsize=10)
    destino = FIGURES / "fluxo_diagnostico_ate_decisao.svg"
    fig.savefig(destino, format="svg", bbox_inches="tight")
    plt.close(fig)
    return destino


def validar_queries_na_fixture() -> dict:
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE transactions (step INTEGER, type VARCHAR, amount DOUBLE,"
        " nameOrig VARCHAR, oldbalanceOrg DOUBLE, newbalanceOrig DOUBLE,"
        " nameDest VARCHAR, oldbalanceDest DOUBLE, newbalanceDest DOUBLE,"
        " isFraud INTEGER, isFlaggedFraud INTEGER)"
    )
    con.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    FIXTURE)
    con.execute(VIEW_SQL)
    linhas = {}
    resultados = {}
    for nome, sql in QUERIES.items():
        df = con.execute(sql).df()
        linhas[nome] = int(len(df))
        resultados[nome] = df
    matriz = resultados["pilar7_avaliacao_isflaggedfraud"].iloc[0]
    # Esperado à mão na fixture: TP=1, FP=1, FN=3, TN=7.
    assert (int(matriz.tp), int(matriz.fp), int(matriz.fn), int(matriz.tn)) \
        == (1, 1, 3, 7), matriz.to_dict()
    assert abs(float(matriz.precisao) - 0.5) < 1e-9
    assert abs(float(matriz.recall) - 0.25) < 1e-9
    faixa = resultados["pilar6_padrao_valor_sobre_saldo"]
    dreno = faixa[(faixa.type == "TRANSFER")
                  & (faixa.faixa_valor_sobre_saldo == "valor_>=99%_do_saldo")]
    assert int(dreno.iloc[0].qtd_transacoes) == 3
    assert int(dreno.iloc[0].qtd_fraudes_rotuladas) == 2
    con.close()
    return {
        "fixture": "12 linhas sintéticas inventadas neste script, "
                   "só para validar sintaxe/lógica das queries",
        "queries_executadas": sorted(QUERIES),
        "linhas_retornadas_por_query_na_fixture": linhas,
        "checagens_manuais": {
            "matriz_isflaggedfraud_esperada": {"tp": 1, "fp": 1, "fn": 3, "tn": 7},
            "precisao_esperada": 0.5,
            "recall_esperado": 0.25,
            "transfer_valor_maior_igual_99pct_saldo": {
                "transacoes": 3, "fraudes": 2},
            "status": "passou (asserts no script)",
        },
        "aviso": "NENHUM número da fixture é resultado do PaySim.",
    }


def rodar_com_base(csv_path: Path) -> dict:
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE transactions AS SELECT * FROM read_csv_auto(?)",
        [str(csv_path)],
    )
    colunas = [r[0] for r in con.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'transactions'").fetchall()]
    faltando = [c for c in COLUNAS_ESPERADAS if c not in colunas]
    if faltando:
        raise SystemExit(f"CSV sem as colunas esperadas do PaySim: {faltando}; "
                         f"colunas encontradas: {colunas}")
    con.execute(VIEW_SQL)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    tabelas, dfs = [], {}
    for nome, sql in QUERIES.items():
        df = con.execute(sql).df()
        dfs[nome] = df
        destino = RESULTADOS / f"{nome}.csv"
        df.to_csv(destino, index=False)
        tabelas.append(destino.name)
    resumo = con.execute("""
        SELECT COUNT(*) AS n_transacoes, SUM(isFraud) AS n_fraudes,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
                 AS valor_fraude_unidade_simulacao,
               MIN(step) AS step_min, MAX(step) AS step_max
        FROM transactions
    """).df().iloc[0]
    matriz = dfs["pilar7_avaliacao_isflaggedfraud"].iloc[0]

    FIGURES.mkdir(parents=True, exist_ok=True)
    fraude_tipo = dfs["pilar5_fraude_por_tipo"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(fraude_tipo.type, fraude_tipo.valor_fraude_unidade_simulacao,
           color="#33546d")
    ax.set_ylabel("Valor de fraude rotulada (unidade da simulação)")
    ax.set_title("Fraude rotulada por tipo de transação (base informada)")
    fig.savefig(FIGURES / "fraude_por_tipo.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)

    hora = dfs["pilar4_volume_por_hora"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(hora.hora_do_dia, hora.total_transacoes, color="#33546d")
    ax.set_xlabel("Hora do dia simulado")
    ax.set_ylabel("Transações")
    ax.set_title("Volume por hora do dia simulado (base informada)")
    fig.savefig(FIGURES / "volume_por_hora.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)
    con.close()
    return {
        "base_utilizada": csv_path.name,
        "n_transacoes": int(resumo.n_transacoes),
        "n_fraudes_rotuladas": int(resumo.n_fraudes),
        "valor_fraude_unidade_simulacao":
            float(resumo.valor_fraude_unidade_simulacao),
        "step_min": int(resumo.step_min),
        "step_max": int(resumo.step_max),
        "avaliacao_isflaggedfraud": {
            k: (float(matriz[k]) if k not in ("tp", "fp", "fn", "tn")
                else int(matriz[k]))
            for k in matriz.index
        },
        "tabelas_csv": tabelas,
        "figuras_svg": ["fraude_por_tipo.svg", "volume_por_hora.svg"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=None,
                        help="CSV do PaySim (base bruta). Sem ele, nenhum "
                             "resultado numérico é produzido.")
    args = parser.parse_args()

    RESULTADOS.mkdir(parents=True, exist_ok=True)
    validacao = validar_queries_na_fixture()
    figura = figura_fluxo()

    metricas: dict = {
        "projeto": "Diagnóstico de fraude em transações simuladas (PaySim) — SQL",
        "posicionamento": "Diagnóstico descritivo, não detector em tempo real. "
                          "Lucas: júnior em dados, 5+ anos de "
                          "administração/finanças/auditoria.",
        "base_bruta_no_repositorio": False,
        "credencial_bigquery_disponivel": False,
        "csv_de_resultado_no_repositorio": False,
        "validacao_sql": validacao,
        "figuras_svg": [figura.name],
        "numeros_removidos_dos_relatorios_antigos": NUMEROS_REMOVIDOS,
        "como_reproduzir_com_a_base":
            "python analise_corrigida.py --csv caminho/paysim.csv "
            "(DuckDB local) ou rode src/BigQuery_Analysis.sql no BigQuery "
            "substituindo seu_projeto.seu_dataset; salve as tabelas de "
            "resultado junto de qualquer número afirmado.",
    }
    if args.csv is None:
        metricas["status"] = "sem_base_nenhum_resultado_reproduzivel"
        metricas["resultado_numerico"] = None
        metricas["explicacao"] = (
            "A base bruta PaySim não está no repositório, não há CSV de "
            "resultado salvo e não há credencial BigQuery neste ambiente. "
            "Portanto nenhum número de resultado (perda, share, pico, taxa) "
            "pode ser reproduzido ou defendido a partir deste repo. O que "
            "foi executado de verdade: as 10 consultas DuckDB sobre uma "
            "fixture sintética de 12 linhas, só para validar sintaxe/lógica."
        )
    else:
        metricas["status"] = "executado_sobre_base_informada"
        metricas["resultado_numerico"] = rodar_com_base(args.csv)
        metricas["explicacao"] = (
            "Números calculados da base informada em --csv, na unidade "
            "monetária da simulação. Não são perda real nem reais."
        )

    destino = RESULTADOS / "metricas.json"
    destino.write_text(json.dumps(metricas, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    print(f"status: {metricas['status']}")
    print(f"queries validadas na fixture sintética: {len(QUERIES)}")
    print(f"métricas: {destino}")
    print(f"figura: {figura}")


if __name__ == "__main__":
    main()

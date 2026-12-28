"""Queries BigQuery do diagnóstico de fraude PaySim.

Diagnóstico descritivo em SQL — não é detector em tempo real.
Valores na unidade monetária da simulação (não converter para R$).
A versão DuckDB equivalente está em ``queries_duckdb.sql`` e o script
completo, em ``src/BigQuery_Analysis.sql``.

Uso:
    from queries import get_pilar6_padrao_valor_saldo
    sql = get_pilar6_padrao_valor_saldo("meu_projeto", "meu_dataset")
"""

DEFAULT_PROJECT = "seu_projeto"
DEFAULT_DATASET = "seu_dataset"


def _view(project: str, dataset: str) -> str:
    return f"`{project}.{dataset}.vw_transactions_enriched`"


def get_view_creation_query(project: str = DEFAULT_PROJECT,
                            dataset: str = DEFAULT_DATASET) -> str:
    return f"""
    CREATE OR REPLACE VIEW `{project}.{dataset}.vw_transactions_enriched` AS
    SELECT
      step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig,
      nameDest, oldbalanceDest, newbalanceDest, isFraud, isFlaggedFraud,
      CAST(FLOOR((step - 1) / 24) + 1 AS INT64) AS dia_simulado,
      MOD(step - 1, 24) AS hora_do_dia,
      CASE
        WHEN type IN ('CASH_OUT', 'TRANSFER') THEN 'OUT'
        WHEN type = 'CASH_IN' THEN 'IN'
        ELSE 'INTERNAL'
      END AS flow_direction
    FROM `{project}.{dataset}.transactions`;
    """


def get_pilar1_fluxo_diario(project: str = DEFAULT_PROJECT,
                            dataset: str = DEFAULT_DATASET) -> str:
    return f"""
    SELECT dia_simulado, flow_direction, COUNT(*) AS qtd_transacoes,
           SUM(amount) AS volume_unidade_simulacao
    FROM {_view(project, dataset)}
    GROUP BY dia_simulado, flow_direction
    ORDER BY dia_simulado, flow_direction;
    """


def get_pilar2_comportamento_clientes(project: str = DEFAULT_PROJECT,
                                      dataset: str = DEFAULT_DATASET) -> str:
    return f"""
    SELECT nameOrig, COUNT(*) AS frequencia_transacoes,
           SUM(amount) AS volume_total_unidade_simulacao,
           ROUND(AVG(amount), 2) AS ticket_medio,
           SUM(isFraud) AS qtd_fraudes_rotuladas
    FROM {_view(project, dataset)}
    GROUP BY nameOrig
    ORDER BY volume_total_unidade_simulacao DESC
    LIMIT 10;
    """


def get_pilar3_market_share(project: str = DEFAULT_PROJECT,
                            dataset: str = DEFAULT_DATASET) -> str:
    # Window function SUM() OVER () no lugar da subquery escalar antiga.
    return f"""
    SELECT type, COUNT(*) AS qtd_transacoes,
           SUM(amount) AS volume_unidade_simulacao,
           ROUND(100.0 * SUM(amount) / SUM(SUM(amount)) OVER (), 2)
             AS share_volume_pct,
           ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)
             AS share_transacoes_pct
    FROM {_view(project, dataset)}
    GROUP BY type
    ORDER BY volume_unidade_simulacao DESC;
    """


def get_pilar4_sazonalidade(project: str = DEFAULT_PROJECT,
                            dataset: str = DEFAULT_DATASET) -> str:
    return f"""
    SELECT hora_do_dia, COUNT(*) AS total_transacoes,
           ROUND(SUM(amount), 2) AS volume_unidade_simulacao,
           SUM(isFraud) AS qtd_fraudes_rotuladas
    FROM {_view(project, dataset)}
    GROUP BY hora_do_dia
    ORDER BY hora_do_dia;
    """


def get_pilar5_inteligencia_fraude(project: str = DEFAULT_PROJECT,
                                   dataset: str = DEFAULT_DATASET) -> str:
    # Todos os tipos aparecem (inclusive zero): concentração conferível.
    return f"""
    SELECT type, COUNT(*) AS qtd_transacoes,
           SUM(isFraud) AS qtd_fraudes_rotuladas,
           SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
             AS valor_fraude_unidade_simulacao,
           ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct,
           ROUND(100.0 * SUM(isFraud) / SUM(SUM(isFraud)) OVER (), 2)
             AS share_das_fraudes_pct
    FROM {_view(project, dataset)}
    GROUP BY type
    ORDER BY valor_fraude_unidade_simulacao DESC;
    """


def get_pilar6_padrao_valor_saldo(project: str = DEFAULT_PROJECT,
                                  dataset: str = DEFAULT_DATASET) -> str:
    """Padrão "esvaziar a conta": amount em relação a oldbalanceOrg.

    taxa_fraude_na_faixa_pct = precisão da regra hipotética de bloquear a
    faixa; share capturada = recall; falsos_positivos = clientes bons
    atingidos. Os três números juntos decidem se a regra presta.
    """
    return f"""
    WITH faixas AS (
      SELECT type, amount, isFraud,
        CASE
          WHEN oldbalanceOrg <= 0 THEN 'saldo_origem_zero_ou_negativo'
          WHEN amount / oldbalanceOrg >= 0.99 THEN 'valor_>=99%_do_saldo'
          WHEN amount / oldbalanceOrg >= 0.95 THEN 'valor_95-99%_do_saldo'
          WHEN amount / oldbalanceOrg >= 0.50 THEN 'valor_50-95%_do_saldo'
          ELSE 'valor_<50%_do_saldo'
        END AS faixa_valor_sobre_saldo
      FROM {_view(project, dataset)}
    )
    SELECT type, faixa_valor_sobre_saldo, COUNT(*) AS qtd_transacoes,
           SUM(isFraud) AS qtd_fraudes_rotuladas,
           COUNT(*) - SUM(isFraud) AS falsos_positivos_se_bloquear,
           ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_na_faixa_pct,
           ROUND(100.0 * SUM(isFraud)
                 / SUM(SUM(isFraud)) OVER (PARTITION BY type), 2)
             AS share_fraudes_do_tipo_capturadas_pct,
           SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
             AS valor_fraude_unidade_simulacao
    FROM faixas
    GROUP BY type, faixa_valor_sobre_saldo
    ORDER BY type, taxa_fraude_na_faixa_pct DESC;
    """


def get_pilar7_avaliacao_flagged(project: str = DEFAULT_PROJECT,
                                 dataset: str = DEFAULT_DATASET) -> str:
    """Precisão/recall/F1 da trava existente isFlaggedFraud vs isFraud."""
    return f"""
    WITH matriz AS (
      SELECT
        SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN 1 ELSE 0 END) AS tp,
        SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0 THEN 1 ELSE 0 END) AS fp,
        SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1 THEN 1 ELSE 0 END) AS fn,
        SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0 THEN 1 ELSE 0 END) AS tn,
        SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN amount ELSE 0 END)
          AS valor_fraude_sinalizado,
        SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_total
      FROM {_view(project, dataset)}
    )
    SELECT tp, fp, fn, tn,
           ROUND(SAFE_DIVIDE(tp, tp + fp), 4) AS precisao,
           ROUND(SAFE_DIVIDE(tp, tp + fn), 4) AS recall,
           ROUND(SAFE_DIVIDE(2 * tp, 2 * tp + fp + fn), 4) AS f1,
           ROUND(SAFE_DIVIDE(tn, tn + fp), 4) AS especificidade,
           valor_fraude_sinalizado, valor_fraude_total,
           ROUND(SAFE_DIVIDE(valor_fraude_sinalizado, valor_fraude_total), 4)
             AS share_valor_fraude_sinalizado
    FROM matriz;
    """


def get_pilar8_velocidade_origem(project: str = DEFAULT_PROJECT,
                                 dataset: str = DEFAULT_DATASET) -> str:
    """Taxa de fraude conforme nº de transações da origem em 24h (window)."""
    return f"""
    WITH velocidade AS (
      SELECT isFraud,
        COUNT(*) OVER (
          PARTITION BY nameOrig ORDER BY step
          RANGE BETWEEN 24 PRECEDING AND CURRENT ROW
        ) AS n_origem_24h
      FROM {_view(project, dataset)}
    )
    SELECT CASE WHEN n_origem_24h >= 5 THEN '5+'
                ELSE CAST(n_origem_24h AS STRING) END
             AS transacoes_origem_24h,
           COUNT(*) AS qtd_transacoes,
           SUM(isFraud) AS qtd_fraudes_rotuladas,
           ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct
    FROM velocidade
    GROUP BY transacoes_origem_24h
    ORDER BY transacoes_origem_24h;
    """


def get_pilar9_destinos_recorrentes(project: str = DEFAULT_PROJECT,
                                    dataset: str = DEFAULT_DATASET) -> str:
    """Destinos recorrentes de fraude rotulada: candidatos a revisão."""
    return f"""
    WITH destinos AS (
      SELECT nameDest, COUNT(*) AS transacoes_recebidas,
             SUM(isFraud) AS fraudes_rotuladas_recebidas,
             SUM(amount) AS volume_recebido_unidade_simulacao
      FROM {_view(project, dataset)}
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
    LIMIT 20;
    """

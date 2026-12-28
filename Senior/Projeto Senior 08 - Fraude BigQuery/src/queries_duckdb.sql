-- ============================================================================
-- Diagnóstico de fraude PaySim — versão DuckDB local (mesma lógica do
-- BigQuery em src/BigQuery_Analysis.sql; muda só o dialeto).
-- Diagnóstico descritivo, não detector em tempo real.
-- Valores na unidade monetária da simulação; não converter para R$.
--
-- Uso manual: crie a tabela `transactions` a partir do CSV do PaySim, ex.:
--   CREATE TABLE transactions AS
--   SELECT * FROM read_csv_auto('paysim.csv');
-- ou rode analise_corrigida.py --csv caminho/paysim.csv, que executa estas
-- consultas e salva as tabelas em resultados/.
-- ============================================================================

-- 0. View enriquecida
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
FROM transactions;

-- PILAR 1: Fluxo por dia simulado e direção
SELECT dia_simulado, flow_direction, COUNT(*) AS qtd_transacoes,
       SUM(amount) AS volume_unidade_simulacao
FROM vw_transactions_enriched
GROUP BY dia_simulado, flow_direction
ORDER BY dia_simulado, flow_direction;

-- PILAR 2: Origens com maior volume
SELECT nameOrig, COUNT(*) AS frequencia_transacoes,
       SUM(amount) AS volume_total_unidade_simulacao,
       ROUND(AVG(amount), 2) AS ticket_medio,
       SUM(isFraud) AS qtd_fraudes_rotuladas
FROM vw_transactions_enriched
GROUP BY nameOrig
ORDER BY volume_total_unidade_simulacao DESC
LIMIT 10;

-- PILAR 3: Participação de cada tipo (window function)
SELECT type, COUNT(*) AS qtd_transacoes,
       SUM(amount) AS volume_unidade_simulacao,
       ROUND(100.0 * SUM(amount) / SUM(SUM(amount)) OVER (), 2) AS share_volume_pct,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_transacoes_pct
FROM vw_transactions_enriched
GROUP BY type
ORDER BY volume_unidade_simulacao DESC;

-- PILAR 4: Volume por hora do dia simulado
SELECT hora_do_dia, COUNT(*) AS total_transacoes,
       ROUND(SUM(amount), 2) AS volume_unidade_simulacao,
       SUM(isFraud) AS qtd_fraudes_rotuladas
FROM vw_transactions_enriched
GROUP BY hora_do_dia
ORDER BY hora_do_dia;

-- PILAR 5: Fraude rotulada por tipo (todos os tipos, inclusive zero)
SELECT type, COUNT(*) AS qtd_transacoes,
       SUM(isFraud) AS qtd_fraudes_rotuladas,
       SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_unidade_simulacao,
       ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct,
       ROUND(100.0 * SUM(isFraud) / NULLIF(SUM(SUM(isFraud)) OVER (), 0), 2) AS share_das_fraudes_pct
FROM vw_transactions_enriched
GROUP BY type
ORDER BY valor_fraude_unidade_simulacao DESC;

-- PILAR 6: Padrão valor ≈ saldo de origem (precisão/recall/falsos positivos
-- da regra hipotética de bloquear cada faixa)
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
       ROUND(100.0 * SUM(isFraud) / NULLIF(SUM(SUM(isFraud)) OVER (PARTITION BY type), 0), 2)
         AS share_fraudes_do_tipo_capturadas_pct,
       SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_unidade_simulacao
FROM faixas
GROUP BY type, faixa_valor_sobre_saldo
ORDER BY type, taxa_fraude_na_faixa_pct DESC;

-- PILAR 7: Avaliação da trava existente isFlaggedFraud (precisão/recall/F1)
WITH matriz AS (
  SELECT
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0 THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1 THEN 1 ELSE 0 END) AS fn,
    SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0 THEN 1 ELSE 0 END) AS tn,
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN amount ELSE 0 END)
      AS valor_fraude_sinalizado,
    SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_total
  FROM vw_transactions_enriched
)
SELECT tp, fp, fn, tn,
       ROUND(tp * 1.0 / NULLIF(tp + fp, 0), 4) AS precisao,
       ROUND(tp * 1.0 / NULLIF(tp + fn, 0), 4) AS recall,
       ROUND(2.0 * tp / NULLIF(2 * tp + fp + fn, 0), 4) AS f1,
       ROUND(tn * 1.0 / NULLIF(tn + fp, 0), 4) AS especificidade,
       valor_fraude_sinalizado, valor_fraude_total,
       ROUND(valor_fraude_sinalizado * 1.0 / NULLIF(valor_fraude_total, 0), 4)
         AS share_valor_fraude_sinalizado
FROM matriz;

-- PILAR 7b: mesma matriz por tipo
SELECT type,
       SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN 1 ELSE 0 END) AS tp,
       SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0 THEN 1 ELSE 0 END) AS fp,
       SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1 THEN 1 ELSE 0 END) AS fn,
       SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0 THEN 1 ELSE 0 END) AS tn
FROM vw_transactions_enriched
GROUP BY type
ORDER BY type;

-- PILAR 8: Velocidade por origem (window RANGE 24h) resumida
WITH velocidade AS (
  SELECT isFraud,
    COUNT(*) OVER (
      PARTITION BY nameOrig ORDER BY step
      RANGE BETWEEN 24 PRECEDING AND CURRENT ROW
    ) AS n_origem_24h
  FROM vw_transactions_enriched
)
SELECT CASE WHEN n_origem_24h >= 5 THEN '5+' ELSE CAST(n_origem_24h AS VARCHAR) END
         AS transacoes_origem_24h,
       COUNT(*) AS qtd_transacoes,
       SUM(isFraud) AS qtd_fraudes_rotuladas,
       ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct
FROM velocidade
GROUP BY transacoes_origem_24h
ORDER BY transacoes_origem_24h;

-- PILAR 9: Destinos recorrentes de fraude rotulada (revisão, não condenação)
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
       RANK() OVER (ORDER BY fraudes_rotuladas_recebidas DESC) AS ranking_fraudes
FROM destinos
ORDER BY fraudes_rotuladas_recebidas DESC, volume_recebido_unidade_simulacao DESC
LIMIT 20;

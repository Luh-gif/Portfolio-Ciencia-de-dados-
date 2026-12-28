-- ============================================================================
-- Diagnóstico de fraude em transações simuladas (PaySim) — BigQuery (GoogleSQL)
-- Autor: Lucas (júnior em dados; 5+ anos de administração/finanças/auditoria)
--
-- O QUE ISTO É: diagnóstico descritivo em SQL. Mostra ONDE a fraude se
-- concentra, qual padrão merece virar regra e quanto a trava existente
-- (isFlaggedFraud) acerta. NÃO é um detector em tempo real: nenhuma query
-- aqui bloqueia transação nem mede impacto de bloqueio em cliente bom.
--
-- VALORES: `amount` está na unidade monetária da simulação PaySim.
-- Não converter para R$ sem taxa/fonte documentada; não chamar de "perda
-- real" — é soma de valores rotulados como fraude numa base sintética.
--
-- USO: substitua `seu_projeto.seu_dataset` pelo seu projeto/dataset.
-- A tabela `transactions` deve ter as colunas originais do PaySim:
-- step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig, nameDest,
-- oldbalanceDest, newbalanceDest, isFraud, isFlaggedFraud.
-- A versão equivalente para DuckDB local está em src/queries_duckdb.sql.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 0. View enriquecida: step (hora simulada, 1..744) -> dia e hora do dia
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW `seu_projeto.seu_dataset.vw_transactions_enriched` AS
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
FROM `seu_projeto.seu_dataset.transactions`;

-- ----------------------------------------------------------------------------
-- PILAR 1: Fluxo por dia simulado e direção
-- ----------------------------------------------------------------------------
SELECT
  dia_simulado, flow_direction,
  COUNT(*) AS qtd_transacoes,
  SUM(amount) AS volume_unidade_simulacao
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY dia_simulado, flow_direction
ORDER BY dia_simulado, flow_direction;

-- ----------------------------------------------------------------------------
-- PILAR 2: Origens com maior volume (concentração, não "risco" por si só)
-- ----------------------------------------------------------------------------
SELECT
  nameOrig,
  COUNT(*) AS frequencia_transacoes,
  SUM(amount) AS volume_total_unidade_simulacao,
  ROUND(AVG(amount), 2) AS ticket_medio,
  SUM(isFraud) AS qtd_fraudes_rotuladas
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY nameOrig
ORDER BY volume_total_unidade_simulacao DESC
LIMIT 10;

-- ----------------------------------------------------------------------------
-- PILAR 3: Participação de cada tipo no volume (window function real:
-- SUM() OVER () evita a subquery escalar da versão anterior)
-- ----------------------------------------------------------------------------
SELECT
  type,
  COUNT(*) AS qtd_transacoes,
  SUM(amount) AS volume_unidade_simulacao,
  ROUND(100.0 * SUM(amount) / SUM(SUM(amount)) OVER (), 2) AS share_volume_pct,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_transacoes_pct
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY type
ORDER BY volume_unidade_simulacao DESC;

-- ----------------------------------------------------------------------------
-- PILAR 4: Volume por hora do dia simulado (pico de uso, se houver, sai
-- desta tabela — salve o resultado antes de afirmar qualquer horário)
-- ----------------------------------------------------------------------------
SELECT
  hora_do_dia,
  COUNT(*) AS total_transacoes,
  ROUND(SUM(amount), 2) AS volume_unidade_simulacao,
  SUM(isFraud) AS qtd_fraudes_rotuladas
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY hora_do_dia
ORDER BY hora_do_dia;

-- ----------------------------------------------------------------------------
-- PILAR 5: Fraude rotulada por tipo — TODOS os tipos aparecem (inclusive
-- com zero), para a concentração ser conferível e não um filtro escondido
-- ----------------------------------------------------------------------------
SELECT
  type,
  COUNT(*) AS qtd_transacoes,
  SUM(isFraud) AS qtd_fraudes_rotuladas,
  SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_unidade_simulacao,
  ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct,
  ROUND(100.0 * SUM(isFraud) / SUM(SUM(isFraud)) OVER (), 2) AS share_das_fraudes_pct
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY type
ORDER BY valor_fraude_unidade_simulacao DESC;

-- ----------------------------------------------------------------------------
-- PILAR 6: Padrão "esvaziar a conta" — valor em relação ao saldo de origem.
-- É a query que faltava para sustentar (ou derrubar) a hipótese de regra
-- "amount ≈ oldbalanceOrg". Para cada faixa, leia:
--   taxa_fraude_na_faixa_pct = precisão da regra se ela bloqueasse a faixa
--   share_fraudes_capturadas = recall da regra
--   falsos_positivos         = clientes bons que a regra atingiria
-- Regra boa precisa dos três números, não só da precisão.
-- ----------------------------------------------------------------------------
WITH faixas AS (
  SELECT
    type, amount, isFraud,
    CASE
      WHEN oldbalanceOrg <= 0 THEN 'saldo_origem_zero_ou_negativo'
      WHEN amount / oldbalanceOrg >= 0.99 THEN 'valor_>=99%_do_saldo'
      WHEN amount / oldbalanceOrg >= 0.95 THEN 'valor_95-99%_do_saldo'
      WHEN amount / oldbalanceOrg >= 0.50 THEN 'valor_50-95%_do_saldo'
      ELSE 'valor_<50%_do_saldo'
    END AS faixa_valor_sobre_saldo
  FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
)
SELECT
  type,
  faixa_valor_sobre_saldo,
  COUNT(*) AS qtd_transacoes,
  SUM(isFraud) AS qtd_fraudes_rotuladas,
  COUNT(*) - SUM(isFraud) AS falsos_positivos_se_bloquear,
  ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_na_faixa_pct,
  ROUND(100.0 * SUM(isFraud) / SUM(SUM(isFraud)) OVER (PARTITION BY type), 2)
    AS share_fraudes_do_tipo_capturadas_pct,
  SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_unidade_simulacao
FROM faixas
GROUP BY type, faixa_valor_sobre_saldo
ORDER BY type, taxa_fraude_na_faixa_pct DESC;

-- ----------------------------------------------------------------------------
-- PILAR 7: Avaliação da trava existente (isFlaggedFraud) contra o rótulo
-- isFraud. Sem isto, não dá para dizer se a trava atual presta nem quanto
-- uma regra nova melhoraria. Precisão/recall/F1 a partir da matriz.
-- ----------------------------------------------------------------------------
WITH matriz AS (
  SELECT
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0 THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1 THEN 1 ELSE 0 END) AS fn,
    SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0 THEN 1 ELSE 0 END) AS tn,
    SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN amount ELSE 0 END)
      AS valor_fraude_sinalizado,
    SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor_fraude_total
  FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
)
SELECT
  tp, fp, fn, tn,
  ROUND(SAFE_DIVIDE(tp, tp + fp), 4) AS precisao,
  ROUND(SAFE_DIVIDE(tp, tp + fn), 4) AS recall,
  ROUND(SAFE_DIVIDE(2 * tp, 2 * tp + fp + fn), 4) AS f1,
  ROUND(SAFE_DIVIDE(tn, tn + fp), 4) AS especificidade,
  valor_fraude_sinalizado,
  valor_fraude_total,
  ROUND(SAFE_DIVIDE(valor_fraude_sinalizado, valor_fraude_total), 4)
    AS share_valor_fraude_sinalizado
FROM matriz;

-- Mesma avaliação por tipo de transação (a trava pode funcionar num canal
-- e falhar em outro):
SELECT
  type,
  SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 1 THEN 1 ELSE 0 END) AS tp,
  SUM(CASE WHEN isFlaggedFraud = 1 AND isFraud = 0 THEN 1 ELSE 0 END) AS fp,
  SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 1 THEN 1 ELSE 0 END) AS fn,
  SUM(CASE WHEN isFlaggedFraud = 0 AND isFraud = 0 THEN 1 ELSE 0 END) AS tn
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
GROUP BY type
ORDER BY type;

-- ----------------------------------------------------------------------------
-- PILAR 8: Velocidade por conta de origem (window functions de verdade):
-- para cada transação, quantas a mesma origem fez nas 24 horas simuladas
-- anteriores e quanto somou. Rajada + esvaziamento é o padrão a testar
-- como regra — aqui ele é só medido, não vira bloqueio.
-- ----------------------------------------------------------------------------
SELECT
  step, type, nameOrig, amount, oldbalanceOrg, isFraud,
  COUNT(*) OVER w AS transacoes_origem_24h_anteriores_inclusive,
  SUM(amount) OVER w AS volume_origem_24h_anteriores_inclusive,
  LAG(step) OVER (PARTITION BY nameOrig ORDER BY step) AS step_transacao_anterior,
  ROW_NUMBER() OVER (PARTITION BY nameOrig ORDER BY step) AS ordem_na_conta
FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
WINDOW w AS (
  PARTITION BY nameOrig ORDER BY step
  RANGE BETWEEN 24 PRECEDING AND CURRENT ROW
)
ORDER BY nameOrig, step
LIMIT 1000;  -- amostra para inspeção; para produção, agregue ou filtre

-- Resumo da rajada: taxa de fraude conforme o nº de transações da origem
-- na janela de 24h (testa se "velocidade" separa fraude de uso normal).
WITH velocidade AS (
  SELECT
    isFraud,
    COUNT(*) OVER (
      PARTITION BY nameOrig ORDER BY step
      RANGE BETWEEN 24 PRECEDING AND CURRENT ROW
    ) AS n_origem_24h
  FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
)
SELECT
  CASE WHEN n_origem_24h >= 5 THEN '5+' ELSE CAST(n_origem_24h AS STRING) END
    AS transacoes_origem_24h,
  COUNT(*) AS qtd_transacoes,
  SUM(isFraud) AS qtd_fraudes_rotuladas,
  ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_pct
FROM velocidade
GROUP BY transacoes_origem_24h
ORDER BY transacoes_origem_24h;

-- ----------------------------------------------------------------------------
-- PILAR 9: Destinos recorrentes de fraude rotulada (candidatos a revisão,
-- não "contas mula" comprovadas: destino frequente também pode ser
-- comerciante legítimo — confira o tipo e o perfil antes de concluir)
-- ----------------------------------------------------------------------------
WITH destinos AS (
  SELECT
    nameDest,
    COUNT(*) AS transacoes_recebidas,
    SUM(isFraud) AS fraudes_rotuladas_recebidas,
    SUM(amount) AS volume_recebido_unidade_simulacao
  FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
  GROUP BY nameDest
  HAVING SUM(isFraud) > 0
)
SELECT
  nameDest, transacoes_recebidas, fraudes_rotuladas_recebidas,
  volume_recebido_unidade_simulacao,
  RANK() OVER (ORDER BY fraudes_rotuladas_recebidas DESC) AS ranking_fraudes
FROM destinos
ORDER BY fraudes_rotuladas_recebidas DESC, volume_recebido_unidade_simulacao DESC
LIMIT 20;

# LTV no BigQuery — SQL corrigido com janelas separadas (TheLook)

> **Status honesto:** este SQL está pronto para rodar, mas **ainda não foi
> executado** sobre o TheLook neste repositório (sem acesso ao BigQuery aqui,
> nenhum `ML.EVALUATE` salvo). Nenhum número de LTV, CAC ou receita deste
> projeto pode ser afirmado até rodar e salvar a avaliação. A demonstração
> local executada é a simulação didática de `analise_corrigida.py`, que
> **não** é resultado do TheLook.
>
> Autor: Lucas — júnior em dados, 5+ anos de administração/finanças/auditoria.

## O erro da versão anterior (vazamento)

A query antiga agregava o período inteiro por cliente e treinava
`linear_reg` para prever `total_revenue` usando `total_orders` e
`avg_order_value` **do mesmo período**. Como receita total ≈ pedidos ×
ticket médio, o modelo reconstruía o passado em vez de prever o futuro —
qualquer métrica sairia inflada e inútil para decisão. Além disso,
`account_age_days` e `recency_days` eram calculados até `CURRENT_DATE`,
ou seja, com informação posterior ao que se quer prever.

## Desenho corrigido

| Elemento | Definição |
|---|---|
| Cohort | Data da **primeira compra** válida do cliente |
| Janela de observação | `[primeira_compra, primeira_compra + 90 dias)` — só daqui saem variáveis |
| Janela alvo | `[primeira_compra + 90 dias, primeira_compra + 270 dias)` — receita aqui é o alvo |
| Elegibilidade | Só clientes cuja janela alvo já fechou na base (sem alvo censurado) |
| Divisão treino/teste | **Temporal**, por cohort: cohorts antes da data de corte treinam, depois testam |
| Perfil | Idade/gênero/país/canal e idade da conta **na primeira compra** (não hoje) |
| Avaliação | `ML.EVALUATE` no teste + baseline da média + captura de receita por decil previsto |
| Churn | **Não modelado** neste projeto (ver nota no fim) |

Limitação declarada: clientes que nunca compraram ficam fora (cohort é a
primeira compra). Para decidir CAC de aquisição incluindo quem nunca
compra, a cohort teria que ser a data de cadastro — variante a testar,
não escondida.

## 1. Dataset com janelas separadas

Substitua `seu_projeto.seu_dataset` pelo seu projeto/dataset e ajuste
`data_corte_teste` para uma data que deixe cohorts suficientes dos dois
lados (confira com a query de contagem no passo 4 antes de treinar).

```sql
DECLARE data_corte_teste DATE DEFAULT DATE '2023-01-01';
DECLARE janela_obs_dias INT64 DEFAULT 90;
DECLARE janela_alvo_dias INT64 DEFAULT 180;

CREATE OR REPLACE TABLE `seu_projeto.seu_dataset.ltv_janelas` AS
WITH itens_validos AS (
  SELECT
    oi.user_id,
    oi.order_id,
    oi.product_id,
    oi.sale_price,
    DATE(oi.created_at) AS data_item
  FROM `bigquery-public-data.thelook_ecommerce.order_items` oi
  WHERE oi.status NOT IN ('Cancelled', 'Returned')
),
primeira_compra AS (
  SELECT user_id, MIN(data_item) AS data_primeira_compra
  FROM itens_validos
  GROUP BY user_id
),
limite_base AS (
  SELECT MAX(data_item) AS data_maxima FROM itens_validos
),
cohorts_elegiveis AS (
  SELECT pc.user_id, pc.data_primeira_compra
  FROM primeira_compra pc, limite_base lb
  -- janela alvo completa: sem isso, cliente recente pareceria valer menos
  -- só porque o futuro dele ainda não aconteceu na base
  WHERE DATE_ADD(pc.data_primeira_compra,
                 INTERVAL janela_obs_dias + janela_alvo_dias DAY)
        <= lb.data_maxima
),
observacao AS (
  SELECT
    c.user_id,
    COUNT(DISTINCT i.order_id) AS pedidos_obs_90d,
    SUM(i.sale_price) AS receita_obs_90d,
    SAFE_DIVIDE(SUM(i.sale_price), COUNT(DISTINCT i.order_id))
      AS ticket_obs_90d,
    COUNT(DISTINCT i.product_id) AS produtos_obs_90d,
    COUNT(DISTINCT p.category) AS categorias_obs_90d,
    DATE_DIFF(DATE_ADD(c.data_primeira_compra, INTERVAL janela_obs_dias DAY),
              MAX(i.data_item), DAY) AS recencia_no_fim_da_obs_dias
  FROM cohorts_elegiveis c
  JOIN itens_validos i
    ON i.user_id = c.user_id
   AND i.data_item >= c.data_primeira_compra
   AND i.data_item < DATE_ADD(c.data_primeira_compra,
                              INTERVAL janela_obs_dias DAY)
  LEFT JOIN `bigquery-public-data.thelook_ecommerce.products` p
    ON p.id = i.product_id
  GROUP BY c.user_id, c.data_primeira_compra
),
alvo AS (
  SELECT
    c.user_id,
    COALESCE(SUM(i.sale_price), 0) AS receita_futura_180d,
    COUNT(DISTINCT i.order_id) AS pedidos_futuros_180d  -- só p/ leitura, NUNCA variável
  FROM cohorts_elegiveis c
  LEFT JOIN itens_validos i
    ON i.user_id = c.user_id
   AND i.data_item >= DATE_ADD(c.data_primeira_compra,
                               INTERVAL janela_obs_dias DAY)
   AND i.data_item < DATE_ADD(c.data_primeira_compra,
                              INTERVAL janela_obs_dias + janela_alvo_dias DAY)
  GROUP BY c.user_id
)
SELECT
  c.user_id,
  c.data_primeira_compra,
  IF(c.data_primeira_compra < data_corte_teste, 'treino', 'teste') AS divisao,
  u.age AS idade,
  u.gender AS genero,
  u.country AS pais,
  u.traffic_source AS canal_aquisicao,
  DATE_DIFF(c.data_primeira_compra, DATE(u.created_at), DAY)
    AS idade_conta_na_primeira_compra_dias,
  o.pedidos_obs_90d,
  o.receita_obs_90d,
  o.ticket_obs_90d,
  o.produtos_obs_90d,
  o.categorias_obs_90d,
  o.recencia_no_fim_da_obs_dias,
  a.receita_futura_180d  -- alvo
FROM cohorts_elegiveis c
JOIN observacao o USING (user_id)
JOIN alvo a USING (user_id)
LEFT JOIN `bigquery-public-data.thelook_ecommerce.users` u
  ON u.id = c.user_id;
```

Regras anti-vazamento embutidas: nenhuma variável usa item da janela alvo;
recência é medida no fim da observação, não hoje; idade da conta é na
primeira compra; `pedidos_futuros_180d` nem entra na tabela final.

## 2. Conferência antes de treinar (salvar o resultado)

```sql
SELECT
  divisao,
  COUNT(*) AS clientes,
  MIN(data_primeira_compra) AS cohort_min,
  MAX(data_primeira_compra) AS cohort_max,
  ROUND(AVG(receita_futura_180d), 2) AS receita_futura_media,
  ROUND(100 * AVG(IF(receita_futura_180d = 0, 1, 0)), 2)
    AS pct_receita_futura_zero
FROM `seu_projeto.seu_dataset.ltv_janelas`
GROUP BY divisao;
```

Se o teste tiver poucos clientes ou a receita média dos dois lados for
muito diferente, ajuste `data_corte_teste` e registre o porquê.

## 3. Treino (só cohorts de treino)

```sql
CREATE OR REPLACE MODEL `seu_projeto.seu_dataset.model_ltv_90_180`
OPTIONS (
  model_type = 'linear_reg',
  input_label_cols = ['receita_futura_180d']
) AS
SELECT
  idade, genero, pais, canal_aquisicao,
  idade_conta_na_primeira_compra_dias,
  pedidos_obs_90d, receita_obs_90d, ticket_obs_90d,
  produtos_obs_90d, categorias_obs_90d, recencia_no_fim_da_obs_dias,
  receita_futura_180d
FROM `seu_projeto.seu_dataset.ltv_janelas`
WHERE divisao = 'treino';
```

Regressão linear primeiro porque é o baseline interpretável: se um modelo
complexo não bater a linear e a média, complexidade não se justifica.
`boosted_tree_regressor` é o passo seguinte a comparar, com a mesma
avaliação — não uma promessa de ganho.

## 4. Avaliação no teste temporal (salvar, não só rodar)

```sql
-- 4a. Métricas do modelo no teste
CREATE OR REPLACE TABLE `seu_projeto.seu_dataset.ltv_avaliacao_teste` AS
SELECT * FROM ML.EVALUATE(
  MODEL `seu_projeto.seu_dataset.model_ltv_90_180`,
  (SELECT * FROM `seu_projeto.seu_dataset.ltv_janelas`
   WHERE divisao = 'teste')
);

-- 4b. Baseline: prever a média do treino para todo mundo
WITH media_treino AS (
  SELECT AVG(receita_futura_180d) AS media
  FROM `seu_projeto.seu_dataset.ltv_janelas`
  WHERE divisao = 'treino'
)
SELECT
  AVG(ABS(t.receita_futura_180d - m.media)) AS mae_baseline,
  SQRT(AVG(POW(t.receita_futura_180d - m.media, 2))) AS rmse_baseline
FROM `seu_projeto.seu_dataset.ltv_janelas` t, media_treino m
WHERE t.divisao = 'teste';

-- 4c. Captura por decil previsto: a métrica que vira decisão
-- (quanto da receita futura real está nos 10% apontados pelo modelo)
CREATE OR REPLACE TABLE `seu_projeto.seu_dataset.ltv_decis_teste` AS
WITH pred AS (
  SELECT
    user_id,
    receita_futura_180d,
    predicted_receita_futura_180d,
    NTILE(10) OVER (ORDER BY predicted_receita_futura_180d DESC)
      AS decil_previsto
  FROM ML.PREDICT(
    MODEL `seu_projeto.seu_dataset.model_ltv_90_180`,
    (SELECT * FROM `seu_projeto.seu_dataset.ltv_janelas`
     WHERE divisao = 'teste')
  )
)
SELECT
  decil_previsto,
  COUNT(*) AS clientes,
  ROUND(AVG(receita_futura_180d), 2) AS receita_futura_media_real,
  ROUND(100 * SUM(receita_futura_180d)
        / SUM(SUM(receita_futura_180d)) OVER (), 2)
    AS share_receita_futura_real_pct
FROM pred
GROUP BY decil_previsto
ORDER BY decil_previsto;
```

**O que salvar junto de qualquer número afirmado:** a saída de 4a
(MAE/RMSE/R² do teste), 4b (baseline) e 4c (decis), mais a data de corte
e os tamanhos de treino/teste do passo 2. Sem isso, não há resultado —
foi exatamente esse o problema da versão anterior.

## 5. Leitura por canal (descritiva, com tamanho da amostra)

Só depois da avaliação, e sempre com `clientes` ao lado: canal com poucos
clientes tem média instável e não sustenta decisão de orçamento sozinho.

```sql
SELECT
  canal_aquisicao,
  COUNT(*) AS clientes,
  ROUND(AVG(receita_futura_180d), 2) AS receita_futura_media_real
FROM `seu_projeto.seu_dataset.ltv_janelas`
WHERE divisao = 'teste'
GROUP BY canal_aquisicao
ORDER BY receita_futura_media_real DESC;
```

## Nota sobre churn

Este projeto **não** modela churn e nenhum relatório deve falar em
"propensão de evasão" a partir dele. Churn exigiria definição própria
(ex.: sem compra por X dias após um período ativo), alvo binário e
avaliação própria. Fica como trabalho futuro declarado, não como
resultado.

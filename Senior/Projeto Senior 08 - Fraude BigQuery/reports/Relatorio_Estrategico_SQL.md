# Relatório técnico SQL — Diagnóstico de fraude PaySim (versão corrigida)

Responsável: Lucas — júnior em dados, 5+ anos de
administração/finanças/auditoria.
Contexto e limites: [`../walkthrough.md`](../walkthrough.md) ·
Executivo: [`Executive_Financial_Analysis_PaySim.md`](Executive_Financial_Analysis_PaySim.md)

## Escopo e estado

Diagnóstico descritivo em SQL sobre base sintética (PaySim). Não é
detector em tempo real e **não há resultado numérico reproduzível neste
repositório**: base bruta ausente, nenhum CSV de resultado, notebook
BigQuery sem outputs. Os gráficos PNG antigos em `images/` foram gerados
localmente com DuckDB (`generate_charts.py`), sem tabela de resultado, e
não são usados como evidência. Afirmações anteriores sem lastro — perda
em "R$ bilhões", "85% de probabilidade quando valor = saldo", "−40% de
perdas", window functions que não existiam — foram removidas; a lista
está em `../resultados/metricas.json`.

## Consultas (BigQuery e DuckDB, mesma lógica)

Arquivos: `../src/BigQuery_Analysis.sql`, `../src/queries_duckdb.sql`,
`../src/queries.py`. Pilares:

1. Fluxo por dia simulado e direção.
2. Origens de maior volume (concentração, não risco por si só).
3. Share de volume/transações por tipo — window function `SUM() OVER ()`.
4. Volume por hora do dia simulado.
5. Fraude rotulada por tipo, todos os tipos na tabela (zero inclusive):
   quantidade, valor na unidade da simulação, taxa e share das fraudes.
6. **Padrão valor/saldo** — faixas de `amount / oldbalanceOrg` por tipo
   com taxa de fraude na faixa (precisão da regra hipotética), share das
   fraudes capturadas (recall) e falsos positivos se bloquear. Era a
   query que faltava para a hipótese "esvaziar a conta".
7. **Avaliação de `isFlaggedFraud`** — TP/FP/FN/TN, precisão, recall, F1,
   especificidade e share do valor sinalizado, geral e por tipo. Sem
   isso não dá para saber se a trava atual presta.
8. **Velocidade por origem** — window `RANGE BETWEEN 24 PRECEDING AND
   CURRENT ROW`; taxa de fraude conforme transações da origem em 24h.
9. Destinos recorrentes de fraude rotulada com `RANK()` — candidatos a
   revisão, não contas mula comprovadas.

Exemplo (pilar 6, trecho BigQuery; completo no arquivo SQL):

```sql
WITH faixas AS (
  SELECT type, amount, isFraud,
    CASE
      WHEN oldbalanceOrg <= 0 THEN 'saldo_origem_zero_ou_negativo'
      WHEN amount / oldbalanceOrg >= 0.99 THEN 'valor_>=99%_do_saldo'
      WHEN amount / oldbalanceOrg >= 0.95 THEN 'valor_95-99%_do_saldo'
      WHEN amount / oldbalanceOrg >= 0.50 THEN 'valor_50-95%_do_saldo'
      ELSE 'valor_<50%_do_saldo'
    END AS faixa_valor_sobre_saldo
  FROM `seu_projeto.seu_dataset.vw_transactions_enriched`
)
SELECT type, faixa_valor_sobre_saldo, COUNT(*) AS qtd_transacoes,
       SUM(isFraud) AS qtd_fraudes_rotuladas,
       COUNT(*) - SUM(isFraud) AS falsos_positivos_se_bloquear,
       ROUND(100.0 * AVG(isFraud), 4) AS taxa_fraude_na_faixa_pct
FROM faixas
GROUP BY type, faixa_valor_sobre_saldo;
```

## Validação executada

`../analise_corrigida.py` executou as 10 consultas DuckDB sobre fixture
sintética de 12 linhas (só sintaxe/lógica; matriz de `isFlaggedFraud`
conferida à mão: TP=1, FP=1, FN=3, TN=7) e o caminho `--csv` com CSV de
teste. Nenhum número disso é resultado do PaySim. Status salvo em
`../resultados/metricas.json`.

## Como gerar resultado de verdade

Rodar com a base (`--csv paysim.csv` local ou SQL no BigQuery
substituindo `seu_projeto.seu_dataset`), salvar as tabelas de cada pilar
e só então afirmar concentração, pico, taxa do padrão ou desempenho da
trava — sempre na unidade da simulação, sem converter para reais e sem
prometer redução percentual sem premissas de falso positivo e atrito.

# Diagnóstico de fraude em transações simuladas (PaySim) — SQL

Autor: Lucas — júnior em dados, 5+ anos de administração, finanças e
auditoria.

## O que é

Diagnóstico descritivo em SQL sobre o PaySim, dataset público **sintético**
de transações de mobile money com rótulo de fraude. O projeto responde
onde a fraude rotulada se concentra, se o padrão "valor ≈ saldo de
origem" merece virar regra (medindo precisão, recall e falsos positivos)
e quanto a trava existente (`isFlaggedFraud`) acerta.

**Não é um detector de fraude em tempo real.** Nenhuma query aqui bloqueia
transação. Detector seria o passo seguinte, a partir deste diagnóstico.

## Estado dos resultados — leia antes de citar número

A base bruta PaySim **não está neste repositório**, não há CSV de
resultado salvo e o notebook BigQuery está sem outputs. Portanto
**nenhum número de resultado é reproduzível a partir deste repo hoje**:
perda total, share por canal, pico de horário e taxa do padrão
valor≈saldo foram removidos dos relatórios antigos por falta de lastro
(lista completa em `resultados/metricas.json`). Valores do PaySim estão
na unidade monetária da simulação e não devem ser apresentados como
reais nem como perda real.

O que foi executado e salvo: as 10 consultas validadas sobre fixture
sintética de 12 linhas (só sintaxe/lógica), o status em
`resultados/metricas.json` e o diagrama em
`figures/fluxo_diagnostico_ate_decisao.svg`. Os PNGs antigos em
`reports/images/` foram gerados localmente com DuckDB, sem tabela de
resultado, e não são evidência.

## Estrutura

- `walkthrough.md` — contexto, pergunta, método, limites e reprodução.
- `analise_corrigida.py` — roda as consultas em DuckDB local; sem base,
  grava o status honesto; com `--csv paysim.csv`, gera tabelas e figuras.
- `src/BigQuery_Analysis.sql` — SQL completo para BigQuery (pilares 1–9).
- `src/queries_duckdb.sql` — mesma lógica em DuckDB.
- `src/queries.py` — queries BigQuery parametrizadas por projeto/dataset.
- `resultados/metricas.json` — status, validação e números removidos.
- `reports/` — relatórios reescritos sem números sem lastro.

## Como reproduzir

```bash
<python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py"
<python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py" --csv caminho/paysim.csv
```

No BigQuery, substitua `seu_projeto.seu_dataset` no SQL e salve as
tabelas de resultado junto de qualquer número afirmado.

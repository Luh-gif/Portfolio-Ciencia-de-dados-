# Relatório executivo — Diagnóstico de fraude PaySim (versão corrigida)

Responsável: Lucas — júnior em dados, 5+ anos de
administração/finanças/auditoria.
Detalhe técnico e reprodução: [`../walkthrough.md`](../walkthrough.md).

## Resumo

Este projeto é um **diagnóstico em SQL** sobre o PaySim, base pública
**sintética** de mobile money. Ele foi desenhado para responder onde a
fraude rotulada se concentra, se o padrão "esvaziar a conta" (valor ≈
saldo de origem) sustenta uma regra de bloqueio e quanto a trava
existente (`isFlaggedFraud`) acerta — medindo também quantos clientes
bons cada regra atingiria.

**Não há resultado numérico para apresentar ainda.** A base bruta não
está no repositório, não há tabela de resultado salva e o notebook
BigQuery está sem outputs. Os números da versão anterior deste relatório
("R$ 12 bilhões em perdas", shares por canal, pico às 18h, "−40% com
2FA") foram **removidos por falta de lastro**: eram a escala da
simulação rebatizada em reais, resultados de query não salvos e cenário
sem premissas. A lista completa está em `../resultados/metricas.json`.

## O que o projeto entrega hoje

- SQL completo e consistente para BigQuery (`../src/BigQuery_Analysis.sql`)
  e DuckDB local (`../src/queries_duckdb.sql`), incluindo as consultas que
  faltavam: padrão valor/saldo com precisão/recall/falsos positivos,
  avaliação de `isFlaggedFraud` e window functions reais (share,
  velocidade em 24h, ranking de destinos).
- Script executável (`../analise_corrigida.py`) que, sem a base, registra
  o status honesto e valida as consultas numa fixture sintética; com o
  CSV do PaySim, gera as tabelas de resultado e figuras SVG.
- O enquadramento correto: diagnóstico que antecede a regra, não
  "detecção de fraude" nem ROI prometido.

## Decisão recomendada

Nenhuma decisão de bloqueio ou investimento sai deste relatório sem a
base rodada. Com as tabelas salvas, a decisão seria escolher o limiar da
regra pelo equilíbrio entre fraude capturada e cliente bom atingido,
comparar com a trava atual e testar em modo sombra antes de bloquear.
Qualquer estimativa de economia exigiria premissas explícitas de perda
confirmada, fração barrada e custo do falso positivo — nenhuma delas
existe hoje, então nenhum percentual é afirmado.

## Próximos passos

1. Rodar `analise_corrigida.py --csv paysim.csv` (ou o SQL no BigQuery) e
   salvar as tabelas em `resultados/`.
2. Só então reescrever este relatório com os números das tabelas, na
   unidade da simulação, sem converter para reais.
3. Se o padrão valor/saldo se confirmar com falso positivo aceitável,
   desenhar a regra em modo sombra; modelo de classificação é etapa
   posterior, com avaliação temporal e custo de falso positivo.

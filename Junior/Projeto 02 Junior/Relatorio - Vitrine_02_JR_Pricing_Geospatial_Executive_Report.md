# Pricing de combustível (UK) — relatório corrigido

> Nota de correção: a versão anterior falava em "370k registros diários",
> "variação de 25% entre regiões", prêmio de marca de 5–8p e ganhos de
> margem sem cálculo — com a junção preço–posto quebrada por troca de chave.
> Tudo foi recalculado com a junção correta por `node_id`.

Resumo com evidência (detalhes e tabelas em `walkthrough.md` e `resultados/`):

- 371.010 registros em ~60 dias (07/02–07/04/2026), 7.617 postos com preço;
  370.090 registros após limpeza declarada (80–250 pence).
- Alta forte no período: E10 médio semanal de 132,9p para 154,9p; diesel
  B7 de 142,2p para 186,3p. Por isso o índice de competitividade (PCI) é
  calculado dentro de combustível × semana.
- Prêmio de marca real fica em torno de 4p para BP/Shell; supermercados
  ficam abaixo da mediana. Amplitude entre condados: ~7p no E10.
- Sem custo nem volume vendido, nenhum ganho de margem é afirmado.

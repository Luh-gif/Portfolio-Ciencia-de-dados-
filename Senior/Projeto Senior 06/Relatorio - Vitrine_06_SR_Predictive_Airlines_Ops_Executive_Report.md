# Previsão de atraso severo de voo — relatório corrigido

> Nota de correção: a versão anterior afirmava "82% de identificação antes
> do check-in", "R$ 4,8M/US$ 960k de receita protegida", "US$ 1,5M+ de
> mitigação" e "−15% em reacomodação". Nenhum tinha métrica salva; os dois
> valores de receita brigavam entre si. Todos foram removidos.

Resumo com evidência (detalhes em `walkthrough.md` e `resultados/`):

- Base simulada de 800 voos de 2026; 397 (49,6%) com atraso severo.
- Random Forest só com variáveis de planejamento: ROC AUC 0,528 em teste;
  regressão logística (baseline): 0,543. Ou seja, desempenho de acaso —
  nesta base simulada o modelo não prevê atraso severo de forma útil.
- Taxa de severo por aeronave é parecida entre os modelos (46,8%–52,2%);
  não há "Boeing 737 com 40% mais propensão".
- Nenhuma economia foi medida. O valor do projeto é o método validado e a
  conclusão honesta de que seria preciso histórico real para prever.

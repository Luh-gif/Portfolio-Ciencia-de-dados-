# Triagem de auditoria (Isolation Forest) — relatório corrigido

> Nota de correção: a versão anterior afirmava "R$ 2,4M de economia" e
> "85% fumantes com IMC > 30". O valor era a soma dos registros sinalizados
> em US$ (moeda original da base), sem conversão nem prova de recuperação;
> o percentual recalculado é 67,2%.

Resumo com evidência (detalhes em `walkthrough.md` e `resultados/`):

- Base pública de custo de seguro de saúde (1.338 registros), adaptada como
  estudo de caso — não são contas hospitalares nem glosas reais.
- 67 registros sinalizados para revisão prioritária (parâmetro de 5%);
  soma dos valores sinalizados: US$ 2.524.784,28 (valor priorizado, não
  economia). Mediana de US$ 40.904 contra US$ 8.825 nos demais.
- Todos os sinalizados são fumantes; 45 (67,2%) têm IMC acima de 30.
- Anomalia é triagem para auditoria humana, não fraude comprovada. Nenhuma
  recuperação foi medida.

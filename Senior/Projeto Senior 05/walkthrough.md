# Triagem de auditoria com Isolation Forest — estudo de caso auditado

> **Nota de correção (reforma do portfólio):** a versão anterior afirmava
> "R$ 2,4M de economia/exposição" e "85% das cobranças auditáveis em
> fumantes com IMC > 30". O primeiro número era a soma dos valores dos
> registros sinalizados na moeda original da base (US$), rebatizada de
> reais e de economia sem conversão nem prova de recuperação. O segundo,
> recalculado, é 67,2%. Os dois foram corrigidos/removidos abaixo, com os
> resultados salvos em `resultados/`.

## Contexto

Auditoria manual revisa uma amostra aleatória e gasta o mesmo tempo numa
conta normal e numa conta errada. Se a fila de revisão é ordenada pelo
risco, o mesmo time encontra mais erro por hora — e erro em conta de saúde
vira glosa, retrabalho e dinheiro parado.

## Pergunta de negócio

Quais registros merecem auditoria primeiro, quando não existe uma lista
confiável de erros confirmados para treinar um classificador?

## Dados e limitações

- Dataset público **Medical Cost Personal Dataset (Kaggle)**: custo de
  seguro de saúde de 1.338 pessoas (idade, sexo, IMC, filhos, fumante,
  região e `charges`).
- **Não são contas hospitalares nem glosas reais**: não há procedimento,
  prestador, convênio, data nem item de fatura. É uma adaptação de estudo
  de caso, declarada como tal.
- A moeda de `charges` é **US$**, na unidade original da base, sem
  conversão. Todos os valores abaixo estão em US$.

## Raciocínio e técnica

- **Isolation Forest** com `contamination=0.05`: isola registros atípicos
  sem precisar de exemplos rotulados de fraude — exatamente a situação de
  auditoria. Os 5% são um parâmetro escolhido para dimensionar a fila,
  não uma descoberta do modelo.
- **SHAP** calculado sobre o mesmo modelo que gera as sinalizações.
  (Na versão anterior, a figura vinha de um segundo modelo, sem
  fumante/sexo/região; foi descartada.)
- Alternativa a testar numa operação real: prever o custo esperado pelo
  perfil e sinalizar quem cobrou muito acima do previsto (resíduo), que
  costuma ser mais fácil de defender para o auditor.

## Resultado com evidência

Resultados salvos em `resultados/metricas.json`,
`resultados/registros_sinalizados.csv` e
`resultados/perfil_sinalizados.csv`:

- **67 registros sinalizados** (5% de 1.338, pelo parâmetro definido).
- Soma dos `charges` sinalizados: **US$ 2.524.784,28**. Isso é o valor
  total dos registros priorizados para revisão — **não é economia, não é
  exposição recuperável e não está em reais**.
- Mediana de `charges`: **US$ 40.904** nos sinalizados contra
  **US$ 8.825** nos demais — a fila concentra valor alto, como esperado
  de uma triagem.
- **Todos os 67 sinalizados são fumantes** e **45 deles (67,2%) têm
  IMC acima de 30** (não 85%).
- Perfil mediano: idade 44 vs. 39 anos; IMC 32,8 vs. 30,2.

![Distribuição de charges](figures/distribuicao_charges.svg)

![Importância SHAP](figures/shap_importancia.svg)

## O que não dá para concluir

- **Anomalia não é fraude.** Fumante com IMC alto custa mais de verdade;
  parte das sinalizações é custo alto legítimo, não erro de cobrança.
- Nenhuma recuperação, redução de perda ou economia de time foi medida.
  Os números antigos ("−12% nas perdas", "R$ 380 mil em glosas",
  "−40% no custo do time", "22x probabilidade de erro") foram removidos
  por não terem cálculo que os sustente.
- A taxa de 5% não diz qual é a taxa real de erro; ela só dimensiona a fila.

## Decisão que sairia da análise

Usar a lista sinalizada como ordem de revisão e medir, numa amostra
auditada, a taxa de confirmação de erro entre sinalizados versus amostra
aleatória. Só com essa taxa — e com dados reais de fatura — dá para falar
em recuperação e calibrar o tamanho da fila pela capacidade do time.

## Como reproduzir

```bash
python "Senior/Projeto Senior 05/analise_corrigida.py"
```

Gera `resultados/metricas.json`, `registros_sinalizados.csv`,
`perfil_sinalizados.csv`, `shap_importancia.csv` e as figuras SVG.
O notebook antigo fica como registro histórico; a fonte canônica é
`analise_corrigida.py` + `resultados/`.

# Walkthrough — LTV com janelas separadas (TheLook / BigQuery ML)

Autor: Lucas — júnior em dados, com 5+ anos de administração, finanças e
auditoria. Este documento separa o que foi **executado** (simulação
didática local) do que está **pronto mas não executado** (SQL no
TheLook/BigQuery). Nenhum número aqui é resultado do TheLook.

## Contexto

E-commerce que trata todo cliente igual gasta o mesmo para reter quem
compra uma vez e quem sustenta a receita — e pode pagar caro para
adquirir cliente que nunca se paga. Estimar quanto cada cliente tende a
valer nos próximos meses (LTV) orienta orçamento de mídia, desconto,
atendimento prioritário e o teto sensato de CAC por segmento. A base de
estudo é o TheLook eCommerce, dataset público do BigQuery com clientes e
pedidos simulados de um e-commerce de moda.

## Pergunta de negócio

"Com o que sei dos primeiros 90 dias de um cliente, quanto ele tende a
gerar nos 180 dias seguintes — e consigo ordenar os clientes bem o
bastante para investir mais nos de maior valor esperado?"

Repare no desenho da pergunta: ela tem um "antes" (observação) e um
"depois" (alvo). Sem essa separação, não há previsão — há descrição do
passado disfarçada.

## Importância em dinheiro e risco

Se a ordenação funciona, o mesmo orçamento de retenção/aquisição rende
mais: concentra-se esforço onde a receita futura esperada é maior e
evita-se pagar CAC acima do valor esperado do segmento. O risco de fazer
errado é o oposto com falsa confiança: um modelo com vazamento parece
preciso, justifica gasto, e quebra no primeiro mês real. Por isso este
projeto trata o vazamento como o achado principal a corrigir, não como
detalhe técnico.

## Dados e limitações

- **TheLook (alvo do SQL):** tabelas públicas `users`, `order_items` e
  `products`. **Não há acesso ao BigQuery neste ambiente nem dados do
  TheLook no repositório**, e nenhum resultado de avaliação estava salvo.
  Logo, nenhum número de LTV/CAC/receita do TheLook pode ser afirmado.
- **Simulação didática local (o que rodou):** 6.000 clientes sintéticos
  gerados com seed 42 em `analise_corrigida.py`, com qualidade latente
  persistente, canais, pedidos/ticket nos primeiros 90 dias e receita
  nos 180 seguintes (46,1% com receita futura zero). Serve para
  demonstrar método, não para concluir nada sobre cliente real.
- Limitações do desenho: cohort é a primeira compra, então quem nunca
  compra fica fora (para CAC de aquisição seria preciso cohort de
  cadastro); pedidos cancelados/devolvidos são excluídos das duas
  janelas; TheLook é simulado, então mesmo rodando o SQL o resultado é
  estudo de caso, não evidência de mercado.
- **Churn não é modelado** neste projeto. Qualquer menção anterior a
  "propensão de evasão" ou drivers de churn foi removida.

## Raciocínio: o vazamento e por que janelas separadas

A versão anterior agregava o período inteiro e previa `total_revenue`
usando `total_orders` e `avg_order_value` do mesmo período. Como receita
≈ pedidos × ticket, o modelo reconstruía o alvo com peças dele mesmo:
métrica inflada, zero utilidade para decidir futuro. Recência e idade da
conta calculadas até "hoje" vazavam pelo mesmo caminho.

A correção é conceitual antes de ser técnica: **observação** (primeiros
90 dias) separada do **alvo** (180 dias seguintes), nenhuma variável do
futuro, perfil medido na primeira compra, só cohorts com janela alvo
completa (sem censurar quem chegou depois) e divisão treino/teste
**temporal** por cohort — testar em cliente do futuro, como no uso real.
Regressão linear primeiro, por ser baseline interpretável; modelo
complexo só se justifica batendo a linear e a média na mesma avaliação.
Alternativa simples que já orienta decisão sem modelo: LTV histórico por
cohort e RFV — o modelo precisa provar que ordena melhor que isso.

## Método

1. `Queries_SQL_Senior.md` — SQL BigQuery corrigido: dataset com janelas
   separadas, conferência de treino/teste, treino `linear_reg` só nos
   cohorts antigos, `ML.EVALUATE` no teste temporal, baseline da média e
   captura de receita por decil previsto, com instrução explícita do que
   salvar. **Pronto, não executado.**
2. `analise_corrigida.py` — simulação local executada: mesmo desenho de
   janelas em dados sintéticos, comparando modelo com vazamento, modelo
   correto e baseline, com decis do modelo correto. Saídas em
   `resultados/` e figuras SVG em `figures/`.
3. `Dashboard_Senior_LTV.py` — lê só os resultados da simulação,
   rotulados como simulação. Os mocks antigos (LTV por canal, churn,
   forecast aleatório) foram removidos.

## Resultado com evidência (simulação didática, seed 42)

Teste temporal: cohorts 8–11 (1.987 clientes); treino: cohorts 0–7
(4.013). Fonte: `resultados/metricas.json` e
`resultados/comparacao_modelos.csv`.

| Modelo | Alvo | MAE | RMSE | R² |
|---|---|---:|---:|---:|
| Com vazamento (desenho antigo) | receita do período inteiro | 104,75 | 182,16 | **0,83** |
| Correto (90d → 180d) | receita dos 180 dias seguintes | 175,74 | 314,44 | **0,17** |
| Baseline (média do treino) | receita dos 180 dias seguintes | 202,61 | 345,79 | −0,00 |

Leitura: o R² de 0,83 é ilusão de vazamento. O modelo honesto explica
pouco da variação individual (R² 0,17 — normal quando 46% dos clientes
não voltam), mas **ordena** bem melhor que o acaso: os 10% apontados
como maior LTV concentram **28,5% da receita futura real** do teste
(aleatório seria 10%), com receita média futura de 527,3 no decil 1
contra 78,3 no decil 10 (unidade sintética;
`resultados/decis_modelo_correto.csv`). MAE dos dois modelos não é
diretamente comparável porque os alvos diferem. É a captura por decil —
não o R² — que conversa com a decisão de onde investir.

## Números removidos (não defender)

"5% dos clientes = 40% da receita em 12 meses"; LTV de canal +15% no
relatório contra +81% implícito no dashboard mockado; economia de
R$ 45 mil/mês de CAC; +12% de receita; alocação 20% mais eficiente;
"categorias no primeiro mês é o principal preditor" (sem importância
salva); churn e drivers de churn; forecast de 90 dias por passeio
aleatório; links `file:///` locais. Lista também em
`resultados/metricas.json`.

## O que não dá para concluir

- Quem são os clientes valiosos do TheLook, LTV por canal, CAC máximo ou
  efeito em receita: nada disso foi medido na base real de estudo.
- Que R² 0,17 ou captura de 28,5% se repetem fora da simulação: são
  propriedades dos dados sintéticos gerados, úteis só como demonstração.
- Qualquer coisa sobre churn, retenção ou forecast financeiro da empresa.

## Decisão que sairia (com o SQL executado)

Com `ML.EVALUATE`, baseline e decis salvos do TheLook, a decisão seria
definir faixas de investimento por decil previsto (ex.: atendimento e
oferta prioritários no topo, teto de CAC por segmento a partir da
receita futura média real do decil) e validar com teste controlado antes
de escalar. Sem executar, a decisão honesta é não alocar orçamento com
base neste projeto ainda.

## Como reproduzir

```bash
# Simulação didática local (gera resultados/ e figures/)
<python> "Senior/Projeto Senior 07/analise_corrigida.py"

# Dashboard da simulação (depois do passo acima)
streamlit run "Senior/Projeto Senior 07/Dashboard_Senior_LTV.py"
```

Resultado real de estudo: rodar `Queries_SQL_Senior.md` no BigQuery
(substituindo `seu_projeto.seu_dataset` e conferindo a data de corte),
salvar avaliação, baseline e decis, e só então atualizar este
walkthrough com os números do TheLook. Dependências locais: `numpy`,
`pandas`, `scikit-learn`, `matplotlib`; dashboard: `streamlit`, `plotly`.

Arquivos do projeto: [Queries_SQL_Senior.md](Queries_SQL_Senior.md) ·
[analise_corrigida.py](analise_corrigida.py) ·
[Dashboard_Senior_LTV.py](Dashboard_Senior_LTV.py) ·
[Relatório](Relatorio%20-%20Vitrine_07_SR_BigQuery_LTV_Report.md) ·
[resultados/metricas.json](resultados/metricas.json)

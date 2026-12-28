# Segmentação de clientes com K-Means — o que os dados sustentam (e o que não sustentam)

> **Resultado em uma frase:** rodei a segmentação do jeito defensável — escolha de k por
> cotovelo + silhouette, estabilidade entre sementes e perfil em unidades reais — e a
> conclusão honesta é que **esta base não tem estrutura natural de grupos**: o melhor
> silhouette é 0,035 (perto de zero) e mudar a semente do algoritmo produz grupos
> sem relação com os anteriores (ARI ≈ 0,001). Portanto não existem personas validadas
> aqui, e nenhuma campanha deveria ser desenhada sobre estes grupos. O valor do projeto
> é mostrar o método completo **e** o teste que impede vender uma segmentação fictícia.

## Contexto

Uma empresa que trata todos os clientes igual desperdiça dinheiro dos dois lados: dá
desconto para quem compraria sem desconto (queima margem) e ignora quem precisaria de
outra abordagem (perde receita). Segmentação é a tentativa de sair da média única e
enxergar perfis distintos para CRM — oferta, canal e mensagem diferentes por perfil.

## Pergunta de negócio

"Existem grupos naturais de clientes nesta base, quantos são, como cada um se comporta
e quanto cada um representa do gasto?" A parte "existem?" vem primeiro de propósito:
antes de nomear persona e desenhar campanha, é preciso testar se há estrutura para
segmentar. Se não houver, a decisão correta é não segmentar sobre esta base.

## Por que importa em dinheiro/risco

- **Risco de agir sobre grupo fictício:** campanha, desconto e verba alocados por um
  segmento que só existe por causa da semente do algoritmo são gasto sem retorno
  esperado — e o relatório bonito esconde isso até o resultado não vir.
- **Risco de credibilidade:** afirmar "18% da base gera 42% do faturamento" ou
  "recuperar R$ 1,2M/ano" sem a conta salva (como fazia a versão anterior deste
  projeto) é o tipo de número que um cliente com cabeça de finanças desmonta na
  primeira pergunta. Esses números foram **removidos**: não tinham evidência.
- **Ganho real possível:** se um dia houver base transacional de verdade, o mesmo
  pipeline (critério de k, estabilidade, perfil em unidade real, participação no
  gasto) produz segmentos acionáveis — e o teste de estabilidade diz se dá para
  confiar neles antes de gastar.

## Dados e limitações

- Arquivo: `data/raw/consumer_shopping_trends.csv` — **11.789 registros**, 22 variáveis
  numéricas (idade, renda mensal, horas de internet/redes sociais, anos de smartphone,
  pedidos online/mês, visitas a loja/mês, gasto médio online e em loja, devoluções e
  notas de 1 a 10: confiança em pagamento online, familiaridade com tecnologia,
  lealdade à marca, impulso, sensibilidade a desconto/frete etc.) e 3 categóricas
  (`gender`, `city_tier`, `shopping_preference`).
- **Fonte, país, data e moeda não documentados.** Renda e gastos têm valores altos
  (mediana de renda mensal ≈ 131.916 na unidade original); não dá para afirmar que é
  real, nem de que mercado. Todo valor monetário aqui é citado na **unidade original
  da base**, sem símbolo de moeda.
- **86,9% da base prefere loja física** (`Store`: 10.244 registros), contra 10,0%
  online e 3,1% híbrido. Para um projeto de inteligência de e-commerce/CRM, isso muda
  a conversa: o canal dominante declarado é a loja.
- Não há ID de cliente, histórico de compras, data de última compra nem churn. É uma
  foto de comportamento declarado, não o histórico de uma loja. Por isso **não é RFV**:
  sem recência e sem transações, chamar de RFV seria inventar método que não foi feito.
- Qualidade medida antes de tratar: **0 faltantes, 0 duplicados**, assimetria máxima
  |0,128| (distribuições quase simétricas e com teto observado, ex.: notas de 1 a 10).
- Sinal de alerta estrutural: a correlação média absoluta entre as 22 variáveis
  numéricas é **0,006** e a máxima é **0,025** — ou seja, as variáveis praticamente não
  se relacionam entre si. Numa base comportamental real, espera-se alguma correlação
  (renda × gasto, confiança online × pedidos online). Correlação zero em tudo é
  compatível com base sintética/gerada variável a variável — mais um motivo para não
  tratar os grupos como clientes reais.

## Raciocínio: por que essa técnica

- **K-Means** é uma escolha defensável para segmentação exploratória: rápido, fácil de
  explicar para negócio e de transformar em regra de campanha. Ele agrupa por
  proximidade nas variáveis padronizadas.
- Mas K-Means **sempre devolve grupos**, mesmo quando não há estrutura nenhuma — ele
  fatia a nuvem no número de pedaços que você pedir. Por isso o método aqui não é só
  "rodar K-Means": é rodar **com os testes que podem reprovar a segmentação**:
  silhouette (os grupos estão separados ou misturados?), cotovelo (existe um k natural?)
  e estabilidade entre sementes (outra inicialização encontra os mesmos grupos?).
- Alternativas consideradas: k-prototypes para incluir as categóricas no agrupamento
  (não mudaria a conclusão diante de correlação ≈ 0 entre tudo); RFV de verdade
  (impossível sem transações/recência); modelo supervisionado de churn/LTV (não há
  alvo nem histórico). A técnica certa para a pergunta "existem grupos?" é
  agrupamento + validação, que é o que foi feito.

## Método

1. **Tratamento documentado, sem corte cego.** A versão anterior cortava todas as
   variáveis nos percentis 5 e 95 (alterando até ~10% de cada variável, sem
   justificativa) e guardava só valores padronizados. Aqui: faltantes seriam imputados
   pela mediana (não há nenhum), **nenhum registro é removido e nenhum valor é
   cortado**, porque as escalas são limitadas e simétricas — não há outlier extremo
   para tratar, e cortar "porque o pipeline corta" destruiria justamente a variação
   que a segmentação procura.
2. **Padronização só para o algoritmo** (`StandardScaler`): sem isso, renda/gasto
   (escala de dezenas de milhares) dominariam a distância e as notas 1–10 não
   contariam. O perfil dos grupos é reportado depois nas **unidades originais**
   (medianas), nunca em valor padronizado — o gráfico antigo de "renda por cluster"
   plotava renda padronizada com título de dinheiro; isso foi corrigido.
3. **Escolha de k por critério declarado:** K-Means (seed 42, `n_init=10`) para
   k = 2..8, registrando inércia (cotovelo) e silhouette médio em amostra fixa de
   5.000 registros. Critério: **maior silhouette**; em empate, menor k.
4. **Estabilidade:** repetir o k escolhido com sementes 0, 1, 7 e 123 e medir o
   Adjusted Rand Index (ARI) contra a seed 42 (1 = mesmos grupos, 0 = relação de acaso).
5. **Perfil e gasto:** medianas de cada grupo nas 22 variáveis, composição das 3
   categóricas e participação aproximada no gasto online
   (`avg_online_spend × monthly_online_orders`, rotulada como aproximação).
6. **Nomes:** só ganharia nome de persona um grupo com perfil distinto e estável.
   Como não é o caso (ver resultado), os grupos têm nomes neutros: **Grupo A** e
   **Grupo B**. Os nomes antigos (Core Lovers, Deal Seekers etc.) vieram de um exemplo
   hipotético colado no notebook, não dos dados — foram removidos.

## Resultado com evidência

### Escolha de k (`resultados/escolha_k.csv`, figura `figures/escolha_k.svg`)

| k | Inércia | Silhouette (amostra 5.000) | Tamanhos dos grupos |
|---|---:|---:|---|
| 2 | 250.414 | **0,0349** | 5.878 / 5.911 |
| 3 | 244.863 | 0,0289 | 3.864 / 4.304 / 3.621 |
| 4 | 240.454 | 0,0287 | 2.949 / 2.970 / 2.917 / 2.953 |
| 5 | 237.122 | 0,0281 | 2.473 / 2.371 / 2.240 / 2.211 / 2.249 |
| 6 | 234.130 | 0,0276 | 2.106 / 1.889 / 1.947 / 1.917 / 1.955 / 1.975 |
| 7 | 231.392 | 0,0274 | 1.748 / 1.629 / 1.634 / 1.756 / 1.605 / 1.659 / 1.758 |
| 8 | 229.053 | 0,0281 | 1.534 / 1.517 / 1.435 / 1.492 / 1.442 / 1.476 / 1.497 / 1.396 |

Leitura: a inércia cai de forma suave, **sem cotovelo** (nenhum k "natural"), e o
silhouette fica entre 0,027 e 0,035 para todo k — perto de zero significa grupos
sobrepostos, sem separação. Pelo critério declarado, o k escolhido é **2**, mas o
valor absoluto reprova a ideia de estrutura: silhouette de 0,035 não é "separação
clara" (a versão anterior afirmava validação por silhouette sem nunca calculá-lo).
Note também que em k=4 os grupos têm ~25% cada — não existe o "grupinho de 18%" do
relatório antigo.

### Estabilidade (`resultados/estabilidade_sementes.csv`)

ARI da seed 42 contra as sementes 0, 1, 7 e 123: **0,0005 / 0,0005 / 0,0006 / 0,0006**
— relação de puro acaso. Traduzindo: se o algoritmo começar de outro ponto, os
"segmentos" são outros clientes. Um segmento que muda inteiro com a semente não pode
receber campanha, meta nem nome de persona.

### Perfil dos dois grupos do critério (`resultados/perfil_grupos_medianas.csv`)

Grupo A: 5.878 registros (49,9%). Grupo B: 5.911 (50,1%). Nas medianas em unidade real,
praticamente **só uma variável separa os grupos**: familiaridade com tecnologia
(mediana 8 no Grupo A contra 3 no Grupo B; diferença de centróides de 1,72
desvio-padrão — ver `figures/diferenca_centroides.svg`). Todo o resto é quase igual:
idade mediana 49 nos dois, renda mensal mediana 129.489 contra 134.107 (diferença de
3,6%), pedidos online/mês 25 contra 24, gasto médio online 71.583 contra 77.178, e as
demais notas diferem no máximo 1 ponto na mediana. Na composição categórica
(`resultados/composicao_categoricas.csv`), gênero e `city_tier` são praticamente
idênticos entre os grupos (~33% cada categoria); a preferência online é 13,1% no
Grupo A contra 6,9% no Grupo B, reflexo da variável de tecnologia que fez o corte —
não de um perfil comportamental amplo. Ou seja: o K-Means com k=2 apenas fatiou a
base no meio de uma variável; com outra semente, fatia outra.

### Participação aproximada no gasto online (`resultados/tamanhos_e_gasto_aproximado.csv`)

Aproximação declarada (`avg_online_spend × monthly_online_orders`, na unidade
original da base; **não é faturamento** — não há transação, moeda nem período
confirmados, e as duas variáveis já entraram no agrupamento):

- Grupo A: 49,9% dos registros → **49,0%** do gasto online aproximado.
- Grupo B: 50,1% dos registros → **51,0%** do gasto online aproximado.

Participação proporcional ao tamanho: não há concentração de gasto em grupo pequeno.
O "18% gera 42%" da versão anterior não existe nestes dados.

## O que não dá para concluir

- **Quem são os clientes de verdade:** fonte/moeda/mercado não documentados e
  correlações ≈ 0 entre tudo indicam base provavelmente sintética; qualquer persona
  daqui seria ficção com gráfico.
- **Churn, risco, LTV ou retorno de campanha:** não há histórico, alvo nem experimento.
  Nenhum número de recuperação de receita, economia logística ou aumento de ticket
  pode sair desta base — os da versão anterior foram apagados por não terem conta.
- **Causalidade:** mesmo que houvesse grupos estáveis, segmentação descritiva mostra
  quem se parece com quem; não prova que uma oferta causa compra. Isso exigiria teste
  com grupo de controle.
- **Que k=2 é "o número certo de segmentos":** k=2 é só o menos pior pelo critério;
  com silhouette 0,035 e ARI ≈ 0, a leitura correta é "não há segmentos naturais aqui".

## Decisão que sairia desta análise

1. **Não desenhar campanha, desconto nem meta por segmento a partir desta base.**
   Economiza-se o gasto de agir sobre grupo fictício.
2. **Documentar a origem da base** (fonte, mercado, moeda, período, como foi coletada)
   antes de apresentá-la como evidência de qualquer coisa; se for sintética, rotular
   como base de estudo.
3. **Para segmentar de verdade:** conseguir dados transacionais da empresa (cliente,
   data, valor, canal, devolução) e rodar este mesmo pipeline — critério de k,
   estabilidade, perfil em unidade real — mais RFV se houver recência. Só nomear
   persona e alocar verba se silhouette e estabilidade sustentarem; depois, testar
   oferta por segmento com grupo de controle antes de prometer retorno.
4. Se a pergunta imediata for canal, o fato defensável da base é outro: 86,9% declaram
   preferir loja física — qualquer estratégia "online-first" precisaria explicar esse
   número antes.

## Como reproduzir

Na raiz do repositório:

```bash
python "Pleno/Projeto Pleno 04/analise_corrigida.py"
```

O script lê `data/raw/consumer_shopping_trends.csv` e regrava tudo: tabelas em
`Pleno/Projeto Pleno 04/resultados/` (`metricas.json`, `escolha_k.csv`,
`estabilidade_sementes.csv`, `perfil_grupos_medianas.csv`,
`centroides_padronizados.csv`, `composicao_categoricas.csv`,
`tamanhos_e_gasto_aproximado.csv`) e figuras SVG em `Pleno/Projeto Pleno 04/figures/`
(`escolha_k.svg`, `diferenca_centroides.svg`, `tamanhos_e_gasto_aproximado.svg`).
Seed fixa (42): rodar de novo produz os mesmos números citados aqui. O notebook e o
`generate_viz.py` antigos ficam como registro histórico; a fonte canônica dos números
é `analise_corrigida.py` + `resultados/`.

---

*Posicionamento honesto: projeto de estudo de um analista júnior em dados com 5+ anos
de administração/finanças/auditoria. O rigor aqui é o de auditoria: número sem
evidência salva não entra; teste que reprova a própria hipótese é reportado, não
escondido.*

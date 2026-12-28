# Benchmarking de preços: quanto custa a cesta de café da manhã em 122 cidades

> **Correção de posicionamento:** este projeto **não é market basket analysis** e não
> usa Apriori — não há transações, clientes nem quantidades vendidas na base, então
> não existe regra de associação para calcular. O que ele faz, e faz com evidência, é
> **benchmarking de preços**: comparar o custo de uma cesta fixa de alimentos entre
> 122 cidades de 80 países, ao longo de 6 meses. A versão anterior chamava correlação
> de preços de "correlação de demanda de 0,91" e prometia +15% de volume e +8% de
> margem com combos; esses números não tinham conta e foram removidos.

## Contexto

Preço de alimento básico varia brutalmente entre cidades por renda, câmbio, imposto,
logística e custo local. Para quem precifica regionalmente, estuda expansão, negocia
com fornecedor ou acompanha inflação de alimentos, a primeira pergunta é simples:
onde a mesma cesta é cara, onde é barata, quais itens pesam nela e como isso se move
no tempo? É essa pergunta que esta base responde — não "o que o cliente compra junto".

## Pergunta de negócio

"Quanto custa a cesta de café da manhã em cada cidade/região, quais itens respondem
por esse custo, como as cidades se comparam entre si e como a cesta média evoluiu
entre out/2025 e mar/2026?" A pergunta antiga ("quais combos montar para aumentar
ticket e margem?") continua valendo dinheiro no varejo, mas exige outro dado
(transações); com preço médio por cidade, respondê-la seria inventar.

## Por que importa em dinheiro/risco

- **Precificação e expansão:** uma rede que usa o mesmo preço nominal em mercados onde
  a cesta custa 3× mais (ou menos) erra margem ou competitividade sem perceber. O
  índice por cidade (média global = 100) é a régua para ajustar preço regional.
- **Risco de credibilidade:** vender correlação de preço entre cidades como
  comportamento de compra é erro conceitual que qualquer entrevistador de dados
  detecta ("cadê o suporte, a confiança e o lift?"). Corrigir o título protege o
  portfólio inteiro.
- **Risco de decisão:** montar combo e desconto esperando +15% de volume a partir de
  uma correlação inventada é gastar margem com base em ficção. Sem transação e sem
  margem na base, nenhuma promessa de volume/margem sai daqui.

## Dados e limitações

- Arquivo: `data/raw/breakfast_basket.csv` — **10.248 registros** = painel completo de
  **122 cidades × 80 países × 6 meses (out/2025 a mar/2026) × 14 itens** monitorados
  (leite, pão, ovos, arroz, queijo, frango, carne bovina, maçã, banana, laranja,
  tomate, batata, cebola, alface). Cada linha traz preço local e em US$, câmbio,
  inflação estimada, índice FAO, população, URL da fonte e o custo da cesta naquela
  cidade-mês.
- **Fonte parcialmente rastreável:** todas as linhas apontam para URLs do **Numbeo**
  (`Source_URL`), plataforma de preços colaborativos — útil para benchmarking, mas não
  é preço auditado de gôndola, e a forma de montar a série de 6 meses não está
  documentada. A data de coleta é única (2026-03-20) para todos os meses, o que
  sugere série reconstruída/modelada, não observação mês a mês em tempo real: a
  evolução mensal deve ser lida com essa cautela.
- **Definição da cesta verificada, não presumida:** `Breakfast_Basket_USD` é
  exatamente **leite (1 L) + pão branco (500 g) + ovos (12) + arroz branco (1 kg)**
  em US$ (erro máximo de 3,6×10⁻¹⁵ ao recomputar nas 732 cidade-meses). Os outros 10
  itens são monitorados, mas **não entram** nesse total — detalhe que a versão
  anterior não deixava claro.
- **Não há** cliente, transação, quantidade vendida (a coluna de quantidade é o
  tamanho da embalagem: 1 kg, 500 g, 12 unidades), custo, margem, promoção nem loja.
  Sem isso: sem market basket, sem elasticidade, sem margem por item.
- Preços em US$ dependem do câmbio usado na conversão; comparar cidades em dólar
  mistura preço local com câmbio — é a régua certa para custo em moeda forte, não
  para poder de compra do morador (isso pediria renda local).

## Raciocínio: por que essa técnica

- A pergunta é de **comparação de custo**, então a técnica é descritiva e auditável:
  agregar o painel cidade-mês sem contar linhas repetidas (a cesta se repete nas 14
  linhas de itens de cada cidade-mês — contar linhas, como fazia o gráfico antigo de
  "mix de categorias", só reflete quantos itens cada categoria tem no desenho da
  cesta, não demanda), rankear cidades, resumir por região/continente, decompor o
  peso de cada item e acompanhar a média mensal.
- **Correlação de preços** entra com a interpretação correta: ela mede se cidades
  caras num item tendem a ser caras em outro (efeito "cidade cara é cara em tudo":
  renda, câmbio, custo local). Ela **não** mede compra conjunta, complementaridade
  nem demanda — e é justamente mostrar isso que desfaz o "combo essencial" antigo.
- Alternativas: agrupar cidades parecidas (cluster de custo) seria um passo seguinte
  legítimo; Apriori/FP-Growth só com transações reais (ver seção final); índice com
  pesos de consumo (ex.: participação no orçamento) exigiria pesos que a base não tem
  — a cesta aqui é de quantidades fixas de embalagem, declarada como tal.

## Método

1. Ler a base bruta e validar preços positivos; montar o painel **cidade-mês**
   (732 observações) pegando a cesta uma única vez por cidade-mês.
2. **Verificar a definição da cesta** recomputando leite+pão+ovos+arroz e comparando
   com a coluna pronta (erro máximo reportado em `resultados/metricas.json`).
3. Estatísticas da cesta (média, mediana, mínimo, máximo) na unidade cidade-mês;
   **ranking de cidades** pela média dos 6 meses, com índice vs. média global = 100.
4. **Custo médio por continente e região** (média de cidade-meses; painel balanceado,
   então cada cidade pesa igual), sempre com o número de cidades ao lado — média de
   região com 2 cidades não tem o mesmo peso de uma com 24.
5. **Peso de cada item**: participação média de cada item da cesta de 4 itens no total
   da cesta e, para os 14 monitorados, na soma dos 14 preços (média das participações
   cidade-mês), com preço médio/mediano em US$.
6. **Matriz de correlação de Pearson dos preços** dos 14 itens (cidade-mês nas linhas),
   salva em CSV e em figura, interpretada como co-movimento de nível de preço entre
   cidades.
7. **Evolução mensal** da cesta média/mediana das 122 cidades, com variação % mês a mês.
8. Figuras em SVG com texto (não imagem rasterizada), geradas pelo mesmo script que
   gera as tabelas — número de gráfico e número de tabela têm a mesma origem.

## Resultado com evidência

### A cesta em números (`resultados/metricas.json`)

- Cesta média: **US$ 9,56**; mediana: **US$ 9,16**; mínima: **US$ 2,84**; máxima:
  **US$ 20,61** (unidade: cidade-mês, 732 observações). A cidade-mês mais cara custa
  **7,3×** a mais barata — não "até 3× entre continentes" como dizia a versão antiga,
  e o intervalo real não é "US$ 8 a US$ 25".

### Ranking de cidades (`resultados/ranking_cidades.csv`, `figures/ranking_cidades.svg`)

Média dos 6 meses. Mais caras: **Vancouver (Canadá) US$ 20,30** (índice 212),
Toronto US$ 19,80 (207), Hong Kong US$ 19,17 (200), Montreal US$ 19,12 (200) e
Taipei US$ 19,01 (199) — ou seja, cerca do dobro da média global. Mais baratas:
**Hyderabad (Índia) US$ 2,93** (índice 31), Chennai US$ 2,98 (31), Delhi US$ 3,02 (32),
Bangalore US$ 3,08 (32) e Tunis (Tunísia) US$ 3,16 (33). A razão entre a média da
cidade mais cara e a da mais barata é **6,9×**. Leitura de negócio: o topo é dominado
por Canadá/East Asia de renda alta e o fundo por Sul da Ásia — é nível de custo da
cidade, não "demanda por café da manhã".

### Custo por continente e região (`resultados/custo_por_regiao_continente.csv`)

Cesta média (US$): América do Norte **14,86** (12 cidades), Oceania 12,98 (6),
Europa 10,13 (41), América do Sul 8,17 (9), Ásia 8,10 (43) e África 6,67 (11).
Por região, os extremos são América do Norte (região) **16,78** (9 cidades) e
Ásia Oriental 13,73 (9) contra Sul da Ásia **3,65** (10) e Norte da África 4,14 (3).
Atenção ao n: Ásia Central tem só 2 cidades (média US$ 5,39) e Norte da África, 3 —
médias regionais com poucas cidades descrevem aquelas cidades, não o continente
inteiro. E média esconde dispersão: a Ásia vai de US$ 2,84 a US$ 19,44 conforme a
cidade.

### Peso de cada item (`resultados/peso_itens_cesta.csv`, `figures/peso_itens_cesta.svg`)

Na cesta oficial de 4 itens, o peso médio é: **ovos (12) 33,7%**, **arroz (1 kg)
30,9%**, pão (500 g) 18,2% e leite (1 L) 17,3%. Ou seja, quem quer entender variação
da cesta olha primeiro para ovo e arroz, não para leite e pão. Entre os 14 itens
monitorados, os preços médios mais altos são carne bovina (US$ 17,05/kg), queijo
(US$ 11,55/kg) e frango (US$ 8,38/kg) — eles dominariam qualquer cesta ampliada
(26,7%, 19,4% e 13,4% da soma dos 14 preços), mas **não fazem parte** da cesta
oficial; misturar as duas coisas foi uma das confusões da versão anterior.

### Correlação de preços recalculada (`resultados/correlacao_precos.csv`, `figures/correlacao_precos.svg`)

- Leite × pão: **0,38**; leite × ovos: **0,35**; pão × ovos: **0,78**;
  leite × banana: **0,86**.
- Não existe o "0,91" antigo, e nem a correlação de preços sustenta leite+pão+ovos
  como bloco coeso (o leite anda mais com banana do que com pão). E, de qualquer
  forma, correlação alta aqui só diz "cidade cara é cara em vários itens" — não diz
  que ninguém compra os itens juntos, nem que um desconto num item puxa o outro.

### Evolução mensal (`resultados/evolucao_mensal.csv`, `figures/evolucao_mensal.svg`)

Cesta média das 122 cidades: out/2025 **US$ 9,35** → nov US$ 9,47 (+1,25%) →
dez US$ 9,62 (+1,54%) → jan/2026 US$ 9,53 (−0,92%) → fev US$ 9,71 (+1,90%) →
mar US$ 9,70 (−0,10%). No período todo, **+3,7%** em 5 intervalos. Com a ressalva da
coleta única em 2026-03-20: trate como série reconstruída a documentar, não como
inflação observada em tempo real, antes de usar para reajuste.

## O que não dá para concluir

- **Compra conjunta, combo, cross-sell:** sem transação, não há como saber o que vai
  junto na sacola. Correlação de preço ≠ comportamento.
- **Margem, elasticidade e volume:** sem custo e sem quantidade vendida, qualquer
  "+15% de volume / +8% de margem" é invenção — foram removidos.
- **Poder de compra do morador:** cesta em US$ sem renda local não diz se é "caro"
  para quem vive lá; diz quanto custa em moeda forte.
- **Inflação real mês a mês:** a construção da série de 6 meses não está documentada
  e a coleta é de uma data só; a variação de +3,7% é o que a base mostra, com essa
  limitação declarada.
- **Representatividade:** 122 cidades escolhidas não são amostra aleatória do mundo,
  e regiões com 2–3 cidades não representam a região.

## Decisão que sairia desta análise

1. **Usar o índice por cidade/região como régua de precificação regional** (média
   global = 100): preço nominal igual em Vancouver (212) e Hyderabad (31) é decisão
   que precisa ser consciente, não default.
2. **Monitorar ovo e arroz primeiro** ao acompanhar o custo da cesta (juntos, ~65% do
   peso médio), e tratar carne/queijo/frango como cesta ampliada separada se a
   empresa quiser acompanhar proteína.
3. **Não aprovar combo/desconto com base neste projeto.** Para decidir bundling, o
   próximo passo é dado transacional (abaixo), não mais correlação de preço.
4. **Documentar a construção da série mensal** (como os 6 meses foram obtidos a partir
   do Numbeo) antes de usar a evolução para reajuste ou projeção.

## O que seria necessário para market basket de verdade

- **Transações:** uma linha por item comprado, com ID da compra/cesta, data, loja,
  produto, quantidade, preço pago e desconto — milhares de cestas reais.
- **Custo/margem por item**, para o combo não otimizar volume destruindo margem.
- Aí sim: **regras de associação (Apriori/FP-Growth)** com suporte (em quantas cestas
  o conjunto aparece), confiança (dado A, qual a chance de B) e lift (quanto acima do
  acaso), filtrando regras triviais e validando em período separado.
- E, para afirmar impacto de combo, **teste controlado** (lojas/período com e sem o
  combo) medindo ticket, margem e canibalização — regra de associação sugere
  hipótese; quem prova retorno é o experimento.

## Como reproduzir

Na raiz do repositório:

```bash
python "Pleno/Projeto Pleno 03/analise_corrigida.py"
```

O script lê `data/raw/breakfast_basket.csv` e regrava tudo: tabelas em
`Pleno/Projeto Pleno 03/resultados/` (`metricas.json`, `ranking_cidades.csv`,
`custo_por_regiao_continente.csv`, `peso_itens_cesta.csv`, `correlacao_precos.csv`,
`evolucao_mensal.csv`) e figuras SVG em `Pleno/Projeto Pleno 03/figures/`
(`ranking_cidades.svg`, `evolucao_mensal.svg`, `peso_itens_cesta.svg`,
`custo_por_continente.svg`, `correlacao_precos.svg`). O notebook e o
`generate_viz.py` antigos ficam como registro histórico; a fonte canônica dos números
é `analise_corrigida.py` + `resultados/`.

---

*Posicionamento honesto: projeto de estudo de um analista júnior em dados com 5+ anos
de administração/finanças/auditoria. Benchmarking bem feito e bem nomeado vale mais
que "market basket" sem transação: o título certo é parte da evidência.*

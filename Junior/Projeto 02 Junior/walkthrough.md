# Pricing de combustível no Reino Unido — quem está caro, quem está barato

> Estudo de caso de monitoramento de preços, refeito com a junção corrigida e
> todos os números rastreáveis até `resultados/`. Posicionamento honesto:
> sou júnior em dados, com 5+ anos de administração/finanças/auditoria — o
> valor aqui é o raciocínio de auditoria sobre os dados, não um modelo
> preditivo nem uma promessa de margem.

## Contexto

Uma rede de postos (ou um posto independente) precisa saber, toda semana, se
o seu preço está acima ou abaixo do mercado — por combustível, por marca
concorrente e por região. Sem isso, o ajuste de preço vira achismo: ou o
posto perde cliente por estar caro sem perceber, ou vende barato demais e
entrega margem.

## Pergunta de negócio

"Quais postos, marcas e condados cobram acima ou abaixo da média de cada
combustível — e quanto, em pence por litro?"

## Por que importa em dinheiro e risco

Em combustível, poucos pence por litro multiplicados pelo volume vendido são
a diferença entre lucro e prejuízo. Mas atenção ao limite: **esta base não
tem custo de aquisição nem volume vendido**, então ela mede posição de preço,
não margem. Qualquer número de ganho ("+2,5% de margem", "£6.000/mês") seria
inventado — a versão anterior deste projeto afirmava números assim e eles
foram removidos.

## Dados e limitações

- `data/raw/price_history.csv`: **371.010 registros** de preço entre
  **07/02/2026 e 07/04/2026** (60 dias), de **7.617 postos** (`node_id`),
  6 combustíveis, preço em pence por litro. São 371 mil registros **no
  período todo** — a versão anterior dizia "370 mil registros diários", o que
  estava errado.
- `data/raw/stations.csv`: cadastro de **7.828 postos**, também com `node_id`.
  A interseção é de **7.595 postos** com preço e cadastro; 22 postos têm preço
  sem cadastro e 233 têm cadastro sem preço.
- **A fonte exata dos dados não está documentada no repositório.** Os arquivos
  têm estrutura de coleta real (timestamps, códigos de posto, preços em
  pence), mas, sem registrar a origem, não dá para garantir cobertura nem
  representatividade do mercado britânico inteiro. É uma pendência declarada.
- Os registros são atualizações de preço em horários irregulares, não um
  painel diário completo: posto que atualiza mais vezes gera mais registros.
  Por isso as agregações por marca/condado usam **uma observação por posto ×
  combustível**.
- O condado está ausente em **4.055 dos 7.828 postos do cadastro (51,8%)**;
  a análise por condado cobre só o subconjunto com condado registrado.
- Não há custo, volume, margem nem localização do concorrente mais próximo.

## Raciocínio: por que essa técnica

Antes de rodar qualquer coisa, três problemas precisavam ser resolvidos:

1. **A junção estava quebrada.** A versão anterior juntava o `node_id` do
   preço (um código longo) contra o `id` numérico da base processada de
   postos — chaves diferentes. Marca e condado vinham vazios, e qualquer
   "prêmio de marca" daquela versão não tinha lastro. A correção é juntar
   `node_id` com `node_id` nas duas bases brutas.
2. **O preço subiu muito no período.** O E10 médio semanal foi de 132,9
   pence (semana 2026-W08) a 154,9 pence (2026-W14), +22,0 pence (+16,6%); o
   B7_STANDARD (diesel) foi de 142,2 a 186,3 pence, +44,1 pence (+31,0%).
   Um índice calculado sobre o período inteiro misturaria "posto caro" com
   "registro feito no fim do período". Por isso o PCI é calculado **dentro de
   cada semana**.
3. **Comparar diesel com gasolina premium não faz sentido.** O índice é
   calculado dentro de cada combustível.

O **PCI (Price Competitiveness Index)** aqui é simples de propósito: é o
z-score do preço dentro de combustível × semana ISO — quantos desvios-padrão
aquele preço está acima (PCI > 0) ou abaixo (PCI < 0) da média daquele
combustível naquela semana. Junto dele reporto o **desvio em pence contra a
mediana da semana**, que é a leitura em dinheiro que um gestor entende.
Alternativa mais forte (próximo passo): comparar cada posto com os
concorrentes num raio geográfico, que é como o varejo de combustível decide
de verdade; o PCI nacional mistura região cara com posto caro.

## Método

1. Limpeza declarada: preços fora da faixa plausível de **80 a 250 pence**
   são removidos e contados. Foram **920 registros removidos** (ex.: preços
   de 0, 1 e até 1.990 pence — erros de registro), restando **370.090**.
2. PCI = z-score dentro de combustível × semana ISO; desvio em pence vs.
   mediana da semana.
3. Uma observação por posto × combustível (média do PCI e do desvio do
   posto) para agregar por marca e condado, só com grupos de **≥30 postos**.
4. Nomes de marca normalizados apenas em variações óbvias (caixa/pontuação:
   "Bp"/"BP", "EG ON THE MOVE"/"Eg On The Move"); nomes compostos como
   "Shell Harvest Energy" não são fundidos com a bandeira principal.

## Resultado (com evidência em `resultados/`)

**Cobertura e nível de preço** (`metricas.json`, `preco_por_combustivel.csv`):
após a limpeza, B7_STANDARD tem 132.274 registros de 7.504 postos (média
165,2p, mediana 165,9p) e E10 tem 110.944 registros de 7.457 postos (média
144,2p, mediana 143,9p). E5: média 160,6p; B7_PREMIUM: 184,5p. HVO (571
registros, 87 postos) e B10 (419 registros, 73 postos) são volumes pequenos
— qualquer média deles deve ser lida com cautela. As médias do período
inteiro misturam o começo barato com o fim caro; a série semanal
(`preco_medio_semanal.csv`, figura `preco_medio_semanal.svg`) é a leitura
correta da tendência.

**Dispersão entre postos** (`dispersao_entre_postos.csv`): o IQR do preço
médio por posto é de **5,9 pence no E10** (p25 140,9p; p75 146,9p) e **7,3
pence no B7_STANDARD** (p25 161,4p; p75 168,8p). Ou seja, mesmo sem sair do
"meio" da distribuição, há vários pence de diferença entre postos — espaço
real de posicionamento. Ressalva: o preço médio do posto no período também
reflete *quando* ele foi observado, por isso a comparação fina usa o PCI.

**Marca** (`pci_por_marca.csv`, figura `pci_por_marca.svg`): entre marcas com
≥30 postos, o desvio médio vs. mediana da semana mostra um padrão claro:

- **Welcome Break** (40 postos, serviços de rodovia) é o extremo: **+21,1p
  no E10** e **+14,3p no B7_STANDARD** acima da mediana semanal.
- **BP** (+4,0p E10; +3,8p B7) e **Shell** (+3,8p E10; +4,7p B7) cobram
  acima da mediana — prêmio de marca existe nesta base, mas é da ordem de
  4 pence, não os "5 a 8 pence" afirmados antes sem cálculo.
- **Supermercados cobram abaixo**: Tesco (−2,9p E10; −4,1p B7), Morrisons
  (−3,0p; −3,0p), Sainsbury's (−3,5p; −4,5p) e Asda (−3,6p; −4,7p).
- Esso fica perto da mediana (+1,2p E10; +1,0p B7), apesar de ser a maior
  rede.

**Condado** (`preco_por_condado.csv`): entre os 40 condados com ≥30 postos
com preço e condado registrado, o desvio médio vai de **+6,2p (Northamptonshire)
a −1,0p (County Durham) no E10** — amplitude de 7,2p — e de +5,2p a −0,9p no
B7_STANDARD (6,1p). Não é a "variação de até 25% entre regiões" da versão
anterior. E vale a ressalva dos 51,8% de condado ausente: é um retrato do
subconjunto registrado, não do país inteiro.

**Dia da semana** (`preco_por_dia_semana.csv`, figura
`desvio_por_dia_semana.svg`): ajustando pela semana, o desvio médio sobe de
segunda (−0,8p E10; −2,2p B7) até domingo (+1,8p E10; +3,0p B7). **Isso não
prova um efeito "dia da semana"**: num período de alta forte, os dias finais
de cada semana tendem a estar mais caros que os iniciais — o padrão é
compatível com a tendência, não com uma regra de calendário. A recomendação
antiga de "ajustar o preço na quinta à noite" não se sustenta.

## O que não dá para concluir

- Ganho de margem ou de receita de qualquer ajuste de preço (sem custo e
  volume).
- Que o prêmio de marca seja causado pela marca em si — localização (rodovia,
  cidade cara) e formato da loja também explicam preço, e não foram
  controlados.
- Guerra de preços local: sem comparar vizinhos num raio, não dá para dizer
  quem está reagindo a quem.
- Representatividade nacional: a fonte não está documentada e o condado falta
  em metade do cadastro.

## Decisão que sairia daqui

Um painel semanal de monitoramento: para cada posto da rede, PCI e desvio em
pence vs. mediana da semana, por combustível, com alerta quando o posto
passa de um limiar (ex.: +3p sustentado por 2 semanas) — e a decisão de
acompanhar, segurar ou testar preço tomada com custo e volume da operação ao
lado. O ganho se mede depois, em teste controlado, não se promete antes.

## Como reproduzir

Da raiz do repositório:

```bash
python "Junior/Projeto 02 Junior/analise_corrigida.py"
```

O script lê `data/raw/price_history.csv` e `data/raw/stations.csv` e regenera
`resultados/metricas.json`, as tabelas CSV em `resultados/` e as figuras SVG
em `figures/` desta pasta. Dependências: pandas e matplotlib.

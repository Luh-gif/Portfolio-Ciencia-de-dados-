# Geomarketing da rede de postos no Reino Unido — o retrato da oferta

> Estudo de caso descritivo da rede de postos, refeito com todos os números
> rastreáveis até `resultados/`. Posicionamento honesto: sou júnior em dados,
> com 5+ anos de administração/finanças/auditoria. Este projeto mostra a
> **oferta** atual; ele não recomenda abertura nem aquisição de posto, porque
> a base não tem demanda.

## Contexto

Quem opera ou quer entrar no varejo de combustível precisa primeiro enxergar
o mapa: quantos postos cada marca tem, onde eles estão, quais serviços
oferecem, quantos funcionam 24h e quais estão fechados. Esse retrato é o
ponto de partida de qualquer conversa de expansão — mas é só o ponto de
partida.

## Pergunta de negócio

"Como é a oferta atual da rede — concentração por marca, serviços
registrados, horário de funcionamento e postos fechados — e o que esta base
**não** permite concluir?"

## Por que importa em dinheiro e risco

Abrir um posto é capital pesado e licença demorada; comprar o ativo errado
ou investir em serviço onde não há demanda imobiliza dinheiro por anos. O
risco que este projeto controla é o de decidir com número inventado: a versão
anterior afirmava "150+ postos inativos para aquisição", "menos de 15% com
carregamento elétrico = oceano azul", LTV e payback — nada disso estava nos
dados. Todos esses números foram removidos e substituídos pelo que a base
realmente mostra.

## Dados e limitações

- `data/raw/stations.csv`: **7.828 postos** com marca, endereço, cidade,
  condado, latitude/longitude, amenidades, combustíveis ofertados, horários
  e situação (fechado temporário/permanente). A versão anterior dizia 7.830;
  o arquivo tem 7.828 registros.
- **A fonte exata não está documentada no repositório.** Sem registrar a
  origem, não dá para garantir que o cadastro cobre todos os postos do país
  nem com que defasagem ele é atualizado. Pendência declarada.
- **Não há demanda**: nada de tráfego, população, renda, volume vendido,
  preço ou custo do ativo. Sem demanda, "oportunidade de expansão" é
  hipótese, não conclusão.
- O condado está ausente em **4.055 postos (51,8%)** e a cidade em 130; a
  leitura geográfica por condado cobre só o subconjunto registrado.
- 53 postos não têm marca registrada.

## Raciocínio: por que essa técnica — e o erro que ela evita

Para um primeiro retrato da rede, análise descritiva bem auditada é o caminho
certo: contagem por marca (concentração), percentual com cada serviço,
listagem de fechados e distribuição geográfica. O ponto de auditoria mais
importante é não confundir **ausência de registro com ausência do serviço**:

- **Carregamento elétrico (EV):** o campo de amenidades só contém seis
  valores em toda a base (AdBlue embalado, banheiro, água, lava-rápido,
  bomba de AdBlue e bomba de GLP). **Nenhum posto (0 de 7.828) tem EV
  registrado porque a fonte não registra carregadores** — não porque a rede
  inteira não tenha nenhum. Concluir "gap de mercado" ou "oceano azul" a
  partir de um campo vazio é o erro clássico que este projeto, corrigido,
  se recusa a cometer: **EV não é mensurável nesta fonte.**

O passo seguinte de valor seria cruzar oferta com demanda (população,
tráfego, renda, distância ao concorrente mais próximo) e com a base de
preços do projeto de pricing — só então ranquear locais faz sentido.

## Método

1. **Normalização de marca com critério documentado:** caixa alta/baixa,
   espaços e pontuação são ignorados, agrupando apenas variações óbvias da
   mesma bandeira ("Bp"/"BP" → BP, 885 postos; "EG ON THE MOVE"/"Eg On The
   Move" → EG On The Move, 288; "SHELL"/"Shell" → Shell, 790). Nomes
   compostos diferentes ("Shell Harvest Energy", "Asda Express") **não** são
   fundidos com a bandeira principal, porque a base não documenta se são a
   mesma operação comercial. Antes: 1.362 nomes distintos; depois: 1.352
   (`marcas_variantes_agrupadas.csv` lista cada agrupamento).
2. Amenidades e combustíveis vêm como listas JSON; cada item vira contagem e
   percentual sobre os 7.828 postos.
3. "24h" = `is_24_hours` verdadeiro em **todos** os dias usuais da semana em
   `opening_times` (também reporto "24h em algum dia").
4. Fechados temporários/permanentes listados posto a posto em CSV.

## Resultado (com evidência em `resultados/`)

**Concentração de marcas** (`postos_por_marca.csv`, figura
`postos_por_marca_top10.svg`): Esso lidera com **1.365 postos (17,4%)**,
seguida de BP com **885 (11,3%)** e Shell com **790 (10,1%)**. As três somam
**3.040 postos, 38,8% da rede** — não os "mais de 40%" da versão anterior.
Depois vêm Tesco (517), Texaco (430), Morrisons (340), Asda (321) e
Sainsbury's (316). O restante é uma cauda longa de bandeiras regionais e
independentes: 1.352 nomes de marca distintos após a normalização.

**Amenidades registradas** (`amenidades.csv`, figura
`amenidades_registradas.svg`): AdBlue embalado em **93,3%** dos postos, água
para enchimento em **55,8%**, banheiro para clientes em **52,6%**, lava-rápido
em **45,5%**, bomba de AdBlue em **13,3%** e bomba de GLP em **3,4%**. São
percentuais de **registro na fonte**: serviço não registrado não é
necessariamente serviço inexistente — e, para EV, o campo simplesmente não
existe (0 registros, limite da fonte).

**Combustíveis ofertados** (`combustiveis_ofertados.csv`): B7_STANDARD em
98,0% dos postos e E10 em 97,9% são praticamente universais; E5 em 79,8% e
B7_PREMIUM em 53,1% diferenciam a oferta; HVO (1,3%) e B10 (1,1%) são nicho.

**Horário e perfil** (`metricas.json`): **3.742 postos (47,8%) funcionam 24h
em todos os dias usuais** da semana (52,8% são 24h em pelo menos um dia).
Postos de rodovia (motorway) são 219 (2,8%) e postos de supermercado, 687
(8,8%).

**Fechados** (`postos_fechados.csv`): **27 postos fechados temporariamente e
0 permanentemente**. Não existem os "150+ inativos" da versão anterior. A
lista completa, com marca, cidade e coordenadas, está no CSV — mas fechado
temporário não é sinônimo de ativo à venda nem de oportunidade.

**Geografia** (`postos_por_cidade_top20.csv`, `postos_por_condado_top20.csv`,
figura `postos_por_cidade_top10.svg`): Londres concentra 156 postos, seguida
de Birmingham (92) e Glasgow (90). Por condado — lembrando que só 3.773
postos têm condado registrado — West Midlands (146), Essex (138) e Kent
(130) lideram o subconjunto registrado.

## O que não dá para concluir

- **Onde abrir, comprar ou investir.** Sem demanda, tráfego, preço, custo do
  ativo e concorrência no raio, qualquer recomendação de abertura/aquisição
  seria chute. Este projeto entrega o mapa da oferta, não a decisão.
- **Gap de carregamento elétrico.** EV não é mensurável nesta fonte (campo
  ausente em 100% dos registros).
- LTV, payback, desconto em ativo "distressed" ou proteção de margem: nenhum
  desses números tem cálculo ou premissa nesta base.
- Que os 27 fechados temporários estejam disponíveis para aquisição, nem por
  que fecharam.

## Decisão que sairia daqui

Nenhuma decisão de investimento sai só deste retrato — e dizer isso é parte
do trabalho. O que sai é a pauta da próxima análise: (1) registrar a fonte e
a cobertura do cadastro; (2) cruzar este mapa com demanda (população,
tráfego, renda) e com os preços do projeto de pricing; (3) só então
ranquear regiões e os 27 fechados temporários como hipóteses a validar em
campo, com custo do ativo na mesa.

## Como reproduzir

Da raiz do repositório:

```bash
python "Junior/Projeto 01 Junior/analise_corrigida.py"
```

O script lê `data/raw/stations.csv` e regenera `resultados/metricas.json`,
as tabelas CSV em `resultados/` e as figuras SVG em `figures/` desta pasta.
Dependências: pandas e matplotlib.

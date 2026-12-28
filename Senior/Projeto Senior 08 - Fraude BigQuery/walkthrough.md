# Walkthrough — Diagnóstico de fraude em transações simuladas (PaySim)

Autor: Lucas — júnior em dados, com 5+ anos de administração, finanças e
auditoria. Este documento descreve o que o projeto faz, o que ele **não**
prova e como reproduzir. Nenhum número de resultado é afirmado aqui,
porque a base não está no repositório (ver "Dados e limitações").

## Contexto

Operações de pagamento perdem dinheiro quando fraude se concentra em
poucos canais de saída e a trava está no lugar errado: travar tudo gera
atrito e falso positivo; não travar nada deixa o vazamento aberto. Antes
de qualquer modelo ou bloqueio, alguém precisa responder com dados onde a
fraude está, qual padrão ela segue e quanto a trava atual acerta. É esse
diagnóstico que este projeto faz, em SQL, sobre o PaySim — dataset
público **sintético** de mobile money (transações simuladas com rótulo de
fraude), usado aqui como estudo de caso.

## Pergunta de negócio

1. Em quais tipos de transação a fraude rotulada se concentra (quantidade,
   valor e taxa)?
2. O padrão "esvaziar a conta" (valor ≈ saldo de origem) separa fraude de
   uso normal o bastante para virar regra — medindo precisão, recall e
   falsos positivos, não só a taxa de fraude na faixa?
3. A trava que já existe na simulação (`isFlaggedFraud`) presta? Qual a
   precisão/recall dela contra o rótulo `isFraud`?
4. Rajada de transações da mesma origem em 24h e destinos recorrentes
   ajudam a priorizar revisão?
5. Qual o volume por hora/dia simulado, para dimensionar operação?

## Importância em dinheiro e risco

Fraude é perda direta mais custo de estorno, suporte e confiança. Mas
bloqueio errado também custa: cliente bom barrado é venda perdida e
churn. Por isso a pergunta certa não é "qual regra pega mais fraude" e
sim "qual regra pega quanta fraude **ao custo de quantos clientes bons
atingidos**". É exatamente o que os pilares 6 e 7 medem. Numa empresa, o
valor em jogo seria a perda confirmada por canal e o custo do falso
positivo — aqui, por ser simulação, os valores ficam na unidade
monetária da base, sem conversão para reais.

## Dados e limitações

- **A base bruta PaySim não está neste repositório** e não há credencial
  BigQuery neste ambiente. Também **não há nenhum CSV de resultado salvo**
  e o notebook `notebooks/BigQuery_SQL_Analysis.ipynb` está sem outputs.
  Consequência direta: **nenhum número de resultado pode ser reproduzido
  ou defendido a partir deste repo hoje** — nem perda total, nem share por
  canal, nem pico de horário, nem taxa do padrão valor≈saldo.
- Os gráficos PNG antigos em `reports/images/` foram gerados localmente
  com DuckDB (`generate_charts.py`), não no BigQuery, e sem a tabela de
  resultado ao lado. Eles não são usados como evidência nesta versão.
- PaySim é sintético: padrões e escala não transferem automaticamente
  para uma operação real. `step` é hora simulada, não relógio real.
- O rótulo `isFraud` é da simulação. Em produção, rótulo vem de
  confirmação posterior (chargeback, investigação), com atraso e ruído.

## Raciocínio: por que SQL diagnóstico, e por que não modelo ainda

Com milhões de transações, agregar no warehouse (BigQuery) ou num motor
colunar local (DuckDB) é o caminho certo — não puxar tudo para o
notebook. SQL descritivo vem antes do modelo porque: (1) mostra se o
problema é concentrado o bastante para regra simples resolver boa parte;
(2) avalia a trava existente, que é o baseline que qualquer modelo
precisa bater; (3) expõe o custo em falso positivo de cada padrão
candidato. Modelo de classificação é o passo seguinte, com alvo, janela
temporal e medição de falso positivo definidos a partir deste
diagnóstico — não um substituto dele. Chamar este projeto de "detecção
de fraude" seria errado: ele **diagnostica** onde a trava deve ficar.

## Método

Consultas em `src/BigQuery_Analysis.sql` (BigQuery) e espelhadas em
`src/queries_duckdb.sql` / `analise_corrigida.py` (DuckDB local):

1. View enriquecida: `step` → dia/hora simulados e direção do fluxo.
2. Fluxo por dia/direção; origens de maior volume; share por tipo com
   window function (`SUM() OVER ()`).
3. Volume por hora do dia simulado.
4. Fraude rotulada por tipo, com **todos** os tipos na tabela (inclusive
   zero), para a concentração ser conferível.
5. **Padrão valor/saldo** (query que faltava): faixas de
   `amount / oldbalanceOrg` por tipo, com taxa de fraude na faixa
   (precisão da regra hipotética), share das fraudes capturadas (recall)
   e falsos positivos se bloquear.
6. **Avaliação de `isFlaggedFraud`** (também faltava): matriz
   TP/FP/FN/TN, precisão, recall, F1, especificidade e share do valor de
   fraude sinalizado, no geral e por tipo.
7. **Velocidade por origem** com window function de verdade
   (`RANGE BETWEEN 24 PRECEDING AND CURRENT ROW`): taxa de fraude
   conforme o nº de transações da origem em 24h simuladas.
8. Destinos recorrentes de fraude rotulada com `RANK()` — candidatos a
   revisão, não "contas mula" comprovadas.

## Resultado com evidência

O que foi executado de verdade nesta correção:

- As 10 consultas DuckDB rodaram sobre uma **fixture sintética de 12
  linhas** criada no próprio `analise_corrigida.py`, só para validar
  sintaxe e lógica, com checagens manuais (matriz esperada TP=1, FP=1,
  FN=3, TN=7; precisão 0,5; recall 0,25 — asserts passaram). **Nenhum
  número da fixture é resultado do PaySim.**
- O caminho com base foi testado com um CSV de teste de 4 linhas: o
  script gera as 10 tabelas CSV e 2 figuras SVG. Essas saídas de teste
  foram removidas; o estado salvo é o "sem base".
- `resultados/metricas.json` registra o status
  `sem_base_nenhum_resultado_reproduzivel` e lista os números removidos.
- `figures/fluxo_diagnostico_ate_decisao.svg` resume o caminho
  diagnóstico → regra candidata → medir falso positivo → decidir.

O que **não** é resultado: qualquer afirmação sobre onde a fraude do
PaySim se concentra neste repo. A concentração em canais de saída é
conhecida da literatura do PaySim e é a hipótese que o pilar 5 testa —
mas hipótese conhecida não substitui a tabela salva.

## Números removidos (não defender)

Registrados também em `resultados/metricas.json`: "R$ 12 bilhões em
perdas" (escala da simulação rebatizada em reais), shares de 42,4%/34,5%,
pico de 640 mil às 18h, "85% de probabilidade quando valor = saldo" (não
havia nem a query), "−40% de perdas com 2FA" (cenário sem premissas),
"clientes acima de R$ 90 milhões", "100% das fraudes em TRANSFER/CASH_OUT"
como fato deste repo, e os rótulos "detecção" e "processamento BigQuery
comprovado" (gráficos foram DuckDB local; notebook sem outputs).

## O que não dá para concluir

- Perda financeira real ou em reais, de qualquer tamanho.
- Que bloquear valor≈saldo, exigir 2FA ou qualquer regra reduziria perda
  em X%: sem precisão/recall/falso positivo medidos na base e sem custo
  do atrito, é chute.
- Que destino recorrente é conta mula; que origem de alto volume é risco.
- Desempenho em tempo real, latência ou comportamento de fraudador real.

## Decisão que sairia (com a base rodada)

Com as tabelas salvas, a decisão seria: escolher o limiar da regra
valor/saldo (e/ou rajada) pelo equilíbrio precisão × recall × falsos
positivos por canal, comparar com o desempenho atual de `isFlaggedFraud`,
e só então propor teste controlado da regra (sombra primeiro: sinalizar
sem bloquear, medir, depois bloquear). Sem a base, a decisão honesta é
não decidir número nenhum.

## Como reproduzir

```bash
# Sem a base (estado atual): valida as queries na fixture e grava o status
<python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py"

# Com a base PaySim em CSV (DuckDB local): gera resultados/*.csv,
# figures/*.svg e metricas.json com números da base informada
<python> "Senior/Projeto Senior 08 - Fraude BigQuery/analise_corrigida.py" --csv caminho/paysim.csv
```

No BigQuery: carregue o PaySim numa tabela `transactions`, substitua
`seu_projeto.seu_dataset` em `src/BigQuery_Analysis.sql` e rode os
pilares, salvando cada tabela de resultado junto de qualquer número que
for afirmado. Dependências locais: `duckdb`, `matplotlib` (figuras SVG).

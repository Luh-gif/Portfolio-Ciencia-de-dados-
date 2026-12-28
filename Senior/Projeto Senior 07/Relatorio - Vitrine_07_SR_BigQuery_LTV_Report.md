# Relatório — LTV com janelas separadas (versão corrigida)

Responsável: Lucas — júnior em dados, 5+ anos de
administração/finanças/auditoria.
Detalhe, método e reprodução: [`walkthrough.md`](walkthrough.md) ·
SQL: [`Queries_SQL_Senior.md`](Queries_SQL_Senior.md)

## Resumo

O projeto estima quanto um cliente tende a gerar nos 180 dias seguintes
a partir dos seus primeiros 90 dias, para orientar onde investir
marketing e atendimento. A versão anterior tinha um erro que invalidava
qualquer número: previa a receita total do período usando pedidos e
ticket médio **do mesmo período** (vazamento — receita ≈ pedidos ×
ticket), não salvou nenhuma avaliação, e o dashboard mostrava dados
mockados que brigavam com o relatório. Churn era citado sem existir
modelo de churn. Tudo isso foi corrigido ou removido.

## O que foi executado de verdade

Uma **simulação didática local** com 6.000 clientes sintéticos (seed 42,
`analise_corrigida.py`), comparando os desenhos em teste temporal por
cohort. **Não são resultados do TheLook.**

| Modelo | R² no teste | Leitura |
|---|---:|---|
| Com vazamento (desenho antigo) | 0,83 | Ilusão: reconstrói o passado |
| Correto (90d → 180d) | 0,17 | Honesto; ordena melhor que o acaso |
| Baseline (média) | −0,00 | Referência mínima |

Os 10% de clientes apontados pelo modelo correto concentraram 28,5% da
receita futura real do teste simulado (aleatório: 10%). Fonte:
`resultados/metricas.json`, `resultados/comparacao_modelos.csv`,
`resultados/decis_modelo_correto.csv`, figuras em `figures/`.

## O que está pronto mas não executado

O SQL corrigido para o TheLook no BigQuery (`Queries_SQL_Senior.md`):
janelas de observação/alvo separadas, cohorts elegíveis sem censura,
divisão temporal, treino, `ML.EVALUATE` no teste, baseline e decis —
com o que salvar explicitado. Sem acesso ao BigQuery neste ambiente,
**nenhum número de LTV, canal, CAC ou receita do TheLook é afirmado**.

## Números removidos

"5% = 40% da receita", LTV de canal (+15% vs +81% do mock), economia de
R$ 45 mil/mês de CAC, +12% de receita, alocação 20% mais eficiente,
principal preditor sem importância salva, churn/drivers e forecast
aleatório. Sem premissas e sem medição, não são estimativas — são
chutes, e saíram.

## Recomendação

Não alocar orçamento com base neste projeto ainda. Próximo passo é
executar o SQL no BigQuery, salvar avaliação/baseline/decis e, se a
ordenação se confirmar, definir investimento por decil previsto com
teste controlado. Numa empresa real, o mesmo desenho roda sobre o
histórico dela, com cohort e janelas ajustados ao ciclo de compra.

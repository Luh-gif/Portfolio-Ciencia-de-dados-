# Previsão de atraso severo de voo — estudo de caso auditado

> **Nota de correção (reforma do portfólio):** a versão anterior deste projeto
> afirmava "82% dos atrasos severos identificados antes do check-in",
> "R$ 4,8M (US$ 960k) de receita protegida", "US$ 1,5M+ de mitigação" e
> "redução de 15% em reacomodação/multas". Nenhum desses números tinha
> métrica salva que o sustentasse, e os dois valores de receita brigavam
> entre si. Todos foram removidos. O que está abaixo é o que o código
> corrigido realmente mediu, com os resultados salvos em `resultados/`.

## Contexto

Atraso de voo custa reacomodação, hotel, alimentação, multa, tripulação
fora de posição e cliente que não volta. Se a operação enxerga o risco
antes, pode proteger primeiro os voos que mais faturam, em vez de tratar
todos igual.

## Pergunta de negócio

Quais voos têm maior chance de atraso severo — e o modelo consegue
identificá-los melhor do que o acaso, usando só informação conhecida
antes do voo?

## Dados e limitações

- Base **simulada** de 800 voos de 2026 (`data/raw/pia_2026_advanced.csv`),
  com rotas como Lahore, Islamabad, Jeddah, Dubai e Londres. A fonte exata
  não está documentada no repositório; não é histórico real de companhia.
- **397 dos 800 voos (49,6%) estão marcados como atraso severo**
  (categoria `Severe`, que nesta base corresponde a 122–240 minutos).
  Numa operação real, metade dos voos com atraso severo seria um colapso —
  sinal claro de simulação.
- Receita total dos 800 voos na simulação: **US$ 92,1 milhões**; a dos voos
  severos, **US$ 46,5 milhões**. Isso é exposição dentro da simulação, não
  perda medida nem economia prometida.
- Passageiros, lotação e clima observado só são conhecidos perto da
  partida. Por isso o modelo principal usa só variáveis de planejamento
  (mês, dia da semana, cidades, tipo de rota, aeronave, duração prevista,
  capacidade, preço do bilhete); uma segunda versão inclui as variáveis
  tardias para comparação.

## Raciocínio e técnica

- **Random Forest** como modelo principal: mistura variáveis numéricas e
  categóricas e captura relações não lineares.
- **Regressão logística** como modelo-base: sem comparar com um modelo
  simples, não dá para afirmar que a floresta era necessária.
- **SHAP** para explicar a previsão — calculado sobre o modelo correto.
  (Na versão anterior, a figura SHAP vinha de um modelo treinado sobre
  dados padronizados em que o alvo era sempre zero; ela foi descartada.)
- Alvo único e documentado: `Delay_Category == 'Severe'`. Split
  estratificado 80/20 (640 treino / 160 teste), seed 42.

## Resultado com evidência

Métricas salvas em `resultados/metricas_modelos.csv` e
`resultados/metricas.json`:

| Conjunto de variáveis | Modelo | Acurácia | Precisão | Recall | F1 | ROC AUC |
|---|---|---|---|---|---|---|
| Planejamento (antes do voo) | Random Forest | 0,525 | 0,519 | 0,532 | 0,525 | **0,528** |
| Planejamento (antes do voo) | Regressão Logística | 0,525 | 0,519 | 0,532 | 0,525 | **0,543** |
| Com variáveis tardias | Random Forest | 0,475 | 0,464 | 0,405 | 0,432 | **0,462** |
| Com variáveis tardias | Regressão Logística | 0,500 | 0,494 | 0,481 | 0,487 | **0,528** |

**Leitura honesta:** AUC perto de 0,5 é desempenho de acaso. Nesta base
simulada, o atraso severo parece gerado sem relação aproveitável com as
variáveis disponíveis — o modelo **não** prevê atraso severo de forma útil,
e incluir variáveis tardias não ajudou. O valor do projeto é o método
(pergunta, validação em teste, baseline, explicação), não um modelo pronto
para operação.

Outros resultados salvos:

- Taxa de atraso severo por aeronave é parecida entre os modelos
  (ATR 72: 46,8%; Airbus A320: 52,2%; Boeing 737: 47,9%; Boeing 777: 51,5%
  — `resultados/severo_por_aeronave.csv`). A afirmação antiga de que o
  Boeing 737 teria "40% mais propensão" não se sustenta.
- Receita por cidade de partida em US$ reais, sem padronização
  (`resultados/receita_por_hub.csv`, figura abaixo). A versão anterior
  somava receita padronizada (z-score) e mostrava valores negativos.

![Importância SHAP](figures/shap_importancia.svg)

![Receita por hub](figures/receita_por_hub.svg)

## O que não dá para concluir

- Nenhuma economia, redução de OPEX ou receita protegida foi medida.
- Não dá para afirmar quais são os "principais fatores" de atraso numa
  operação real: o SHAP aqui explica um modelo sem sinal preditivo, numa
  base simulada.
- Não dá para usar este modelo para decidir reacomodação ou frota reserva.

## Decisão que sairia da análise

Numa empresa real, o próximo passo não seria implantar o modelo: seria
coletar histórico real com variáveis disponíveis no momento da decisão
(horário programado, aeronave e tripulação designadas, previsão do tempo,
atraso do voo anterior da mesma aeronave) e só então treinar e validar —
medindo economia num teste controlado antes de prometer número.

## Como reproduzir

```bash
python "Senior/Projeto Senior 06/analise_corrigida.py"
```

Gera `resultados/metricas.json`, `metricas_modelos.csv`,
`shap_importancia.csv`, `receita_por_hub.csv`, `severo_por_aeronave.csv` e
as figuras SVG. O notebook antigo e `src/ml_pipeline.py` ficam como
registro histórico; a fonte canônica é `analise_corrigida.py` + `resultados/`.

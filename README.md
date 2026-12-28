# Portfólio de dados — Lucas Nascimento Oliveira

Sou profissional de **administração há mais de 5 anos**, com cabeça de
**finanças e auditoria**, migrando para ciência e análise de dados. Em dados,
sou júnior — e este portfólio é apresentado exatamente assim: estudos de
caso auditados, com método, evidência salva e limites declarados.

> **Nota de honestidade (reforma de dezembro/2026):** uma versão anterior
> deste portfólio afirmava impactos como "R$ 7,2M+", "82% de acurácia" e
> economias milionárias que o código não sustentava. Auditei projeto a
> projeto, rodei tudo de novo, salvei as métricas e removi o que não tinha
> lastro. Cada projeto abaixo mostra a pergunta de negócio, o raciocínio,
> o resultado com evidência e o que **não** dá para concluir. Prefiro um
> número pequeno e defensável a um número grande inventado.

## Como eu trabalho

1. **Contexto antes de código:** leio o negócio e entendo o que está
   acontecendo antes de rodar qualquer análise.
2. **Pergunta certa:** formulo a pergunta que o cliente realmente precisa
   responder, em dinheiro ou risco.
3. **Evidência salva:** métrica sem tabela de resultado ao lado não vira
   afirmação. Premissa de cenário é mostrada como premissa.
4. **Limite declarado:** digo o que os dados não permitem concluir.

## Projetos por problema de negócio

| Problema | Projeto | O que foi feito | Resultado com evidência |
|---|---|---|---|
| Risco operacional | [Previsão de atraso severo de voo](Senior/Projeto%20Senior%2006/walkthrough.md) | Random Forest + SHAP vs. baseline, base simulada de 800 voos | AUC 0,528 em teste: **não prevê melhor que o acaso** nesta base simulada — conclusão honesta documentada |
| Auditoria | [Triagem de auditoria com Isolation Forest](Senior/Projeto%20Senior%2005/walkthrough.md) | Fila de revisão priorizada por anomalia, base pública de custo de saúde | 67 de 1.338 registros priorizados; mediana US$ 40.904 vs. US$ 8.825; anomalia ≠ fraude |
| Fraude | [Diagnóstico de fraude em transações (PaySim/SQL)](Senior/Projeto%20Senior%2008%20-%20Fraude%20BigQuery/walkthrough.md) | SQL analítico pronto para BigQuery/DuckDB, com avaliação de regra e padrão de esvaziamento | Base bruta fora do repo: **nenhum número reproduzível** sem ela — documentado, sem invenção |
| Valor do cliente | [LTV com janelas separadas](Senior/Projeto%20Senior%2007/walkthrough.md) | SQL corrigido (observação 90d → previsão 180d) + simulação didática local rotulada | Na simulação: R² 0,83 com vazamento vs. 0,17 no modelo correto — a lição do projeto |
| Clientes | [Segmentação de consumidores](Pleno/Projeto%20Pleno%2004/walkthrough.md) | K-Means com escolha de k por silhouette e teste de estabilidade | Silhouette ~0,03 e ARI ~0: **a base não tem grupos naturais**; personas antigas removidas |
| Preços | [Benchmarking de cesta de alimentos](Pleno/Projeto%20Pleno%2003/walkthrough.md) | Preço de 14 itens em 122 cidades/80 países (Numbeo), 6 meses | Cesta média US$ 9,56; cidade mais cara ≈7× a mais barata; não é market basket |
| Preços | [Monitoramento de preço de combustível](Junior/Projeto%2002%20Junior/walkthrough.md) | 371 mil registros, índice de competitividade por combustível×semana, junção corrigida | Prêmio de marca ~4p; supermercados abaixo da mediana; alta de 17–31% no período |
| Expansão | [Retrato da rede de postos (UK)](Junior/Projeto%2001%20Junior/walkthrough.md) | 7.828 postos: marcas, serviços registrados, fechados | Top 3 marcas = 38,8%; EV ausente na fonte (limite, não gap); 27 fechados temporários |

Visão consolidada do método e das decisões: [walkthrough_mestre.md](walkthrough_mestre.md).

## O que eu posso fazer por uma empresa

- **Organização e análise financeira:** fluxo de caixa, contas a pagar e
  receber, conciliação e conferência de números com cabeça de auditoria.
- **Diagnóstico com dados:** onde o dinheiro vaza, quais clientes/produtos
  sustentam a margem, quais registros merecem auditoria primeiro.
- **Monitoramento de preços e concorrência** com indicadores simples e
  defensáveis.
- **Automação de rotinas administrativas e financeiras** com planilhas,
  Python/SQL e IA aplicada ao processo — sempre com a conta mostrada.

## Estrutura do repositório

- Cada projeto tem `analise_corrigida.py` (script que regenera tudo),
  `resultados/` (métricas e tabelas salvas), `figures/` (gráficos SVG) e
  `walkthrough.md` (contexto, método, resultado e limites).
- `data/raw/` — bases brutas dos estudos de caso (algumas fontes ainda
  precisam ser documentadas; isso está declarado em cada projeto).
- Notebooks antigos ficam como registro histórico do aprendizado; a fonte
  canônica de cada projeto é o script corrigido + `resultados/`.
- As pastas `Junior/`, `Pleno/` e `Senior/` são nomes históricos da
  organização original e **não** representam meu nível de senioridade.

## Como reproduzir

```bash
python -m venv .venv
pip install -r requirements.txt
python "Senior/Projeto Senior 06/analise_corrigida.py"   # exemplo: aviação
python -m pytest                                          # testes
```

---

**Lucas Nascimento Oliveira** — Cientista de Dados

## Contato

Quer organizar o financeiro da sua empresa ou entender seus números com
evidência? Fala comigo:

- **WhatsApp:** [+55 11 94551-7426](https://wa.me/5511945517426)
- **E-mail:** [Bloomix81@gmail.com](mailto:Bloomix81@gmail.com)

# Walkthrough mestre — método, decisões e limites do portfólio

Este documento consolida como os 8 projetos foram auditados e refeitos na
reforma de dezembro/2026, e o que cada um realmente sustenta. Ele substitui
a versão anterior, que afirmava "R$ 7,2M+ de impacto projetado" somando dois
números sem lastro (aviação e hospital). Esse total foi removido.

## O método (o mesmo em todos os projetos)

1. **Contexto e pergunta antes de código.** Cada projeto começa pelo
   problema de negócio e pela pergunta em dinheiro/risco.
2. **Rodar e salvar.** Métrica só vira afirmação com a tabela de resultado
   salva em `resultados/` ao lado do texto.
3. **Baseline e comparação.** Modelo novo precisa vencer o modelo simples
   (regressão logística, média, acaso) para merecer destaque.
4. **Limite declarado.** Fonte não documentada, base simulada, vazamento,
   ausência de registro e falta de dado são escritos no projeto, não
   escondidos.
5. **Nada de economia inventada.** Sem custo, volume ou grupo de controle,
   não há ROI — há, no máximo, exposição ou priorização, rotuladas como tal.

## O que cada projeto sustenta hoje

| Projeto | Conclusão defensável | Limite central |
|---|---|---|
| Atraso severo de voo | Pipeline correto e validado; AUC 0,528 em teste | Base simulada sem sinal: não prevê melhor que o acaso |
| Triagem de auditoria | Fila de 67/1.338 priorizada por anomalia, mediana de valor 4,6× a dos demais | Anomalia ≠ fraude; base é custo de seguro, não fatura hospitalar |
| Fraude PaySim (SQL) | Queries corrigidas e prontas (incl. padrão valor≈saldo e avaliação de `isFlaggedFraud`) | Base bruta fora do repo: nenhum número reproduzível sem ela |
| LTV | SQL com janelas separadas; simulação didática mostra o efeito do vazamento (R² 0,83 → 0,17) | Sem BigQuery/TheLook executado; simulação não é resultado de cliente |
| Segmentação | Escolha de k e estabilidade medidas e salvas | Silhouette ~0,03 e ARI ~0: a base não tem grupos naturais |
| Cesta de alimentos | Benchmarking de preços em 122 cidades, cesta média US$ 9,56 | Sem transações: não é market basket, não fala de combo nem margem |
| Pricing de combustível | 371 mil registros, junção corrigida, índice por combustível×semana | Sem custo/volume: monitoramento, não ganho de margem |
| Rede de postos (UK) | Retrato da oferta: 7.828 postos, top 3 marcas 38,8%, 27 fechados temporários | Sem demanda; EV ausente na fonte não é gap de mercado |

## Decisões técnicas e o porquê

- **Python local (pandas/scikit-learn) como padrão** dos estudos de caso:
  reproduzível por qualquer pessoa que clone o repositório, sem custo de
  nuvem. SQL para BigQuery fica pronto e documentado onde o projeto é de
  warehouse (fraude e LTV), sem afirmar execução que não aconteceu.
- **SHAP só sobre o modelo que gera a decisão**, com importância salva em
  CSV. Explicação de modelo quebrado foi um dos erros corrigidos.
- **Figuras em SVG** geradas pelos scripts corrigidos, com unidade no eixo.
  Gráficos antigos com unidade errada (receita padronizada, renda
  padronizada, mix contando linhas) foram removidos.
- **Testes** em `tests/` rodam com `python -m pytest` e no CI do GitHub.
  Eles cobrem o pipeline de site; os projetos têm a própria evidência em
  `resultados/`.

## Pendências conhecidas

- Documentar a fonte exata das bases de aviação, segmentação, pricing e
  geomarketing (hoje declaradas como não documentadas nos projetos).
- Base PaySim e acesso ao BigQuery para executar fraude e LTV de verdade.
- Notebooks antigos permanecem como registro histórico; alguns ainda
  contêm as afirmações antigas e estão marcados nos walkthroughs como
  não-evidência. A fonte canônica é `analise_corrigida.py` + `resultados/`.
- Contato público (LinkedIn/e-mail) ainda não incluído no README.

## Quem fez

Lucas Nascimento Oliveira — mais de 5 anos de administração, finanças e
auditoria, migrando para dados. Júnior em ciência de dados, sem rótulo
inflado: o diferencial aqui é entender o negócio, fazer a pergunta certa e
só afirmar o que a evidência sustenta.

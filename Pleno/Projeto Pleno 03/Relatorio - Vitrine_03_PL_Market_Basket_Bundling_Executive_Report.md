# Relatório corrigido: Benchmarking de preços da cesta de café da manhã

**Responsável:** Lucas — analista júnior em dados, 5+ anos de administração/finanças/auditoria
**Projeto:** Benchmarking de preços entre cidades (antes intitulado, incorretamente,
"Market Basket Analysis")
**Detalhes, método e reprodução:** ver [`walkthrough.md`](walkthrough.md) e
[`analise_corrigida.py`](analise_corrigida.py); números em [`resultados/`](resultados/).

> **Nota de correção:** a versão anterior afirmava correlação de demanda de 0,91 entre
> leite, pão e ovos, combo com +15% de volume, +8% de margem e cesta entre US$ 8 e
> US$ 25. Nada disso tinha conta: não há transações nem margem na base, e a correlação
> recalculada de leite × pão é 0,38. Esses números foram removidos e o projeto foi
> renomeado para o que ele é: benchmarking de preços/custo de cesta.

## Resumo

Painel de preços de 14 itens de alimentos em **122 cidades de 80 países**, 6 meses
(out/2025–mar/2026), 10.248 registros, com URLs do Numbeo como fonte por cidade. A
cesta oficial da base foi verificada numericamente: **leite (1 L) + pão branco
(500 g) + ovos (12) + arroz branco (1 kg)**, em US$. Não é market basket: sem
transações, não há Apriori, suporte, confiança, lift, elasticidade nem margem para
calcular — e correlação de preços entre cidades mede "cidade cara é cara em tudo",
não compra conjunta.

## Números com evidência

- Cesta média **US$ 9,56**, mediana US$ 9,16, mínima US$ 2,84, máxima US$ 20,61
  (732 cidade-meses); razão máximo/mínimo de 7,3×.
- Cidade mais cara na média do período: **Vancouver (Canadá), US$ 20,30** (índice 212
  vs. média global = 100); mais barata: **Hyderabad (Índia), US$ 2,93** (índice 31);
  razão de 6,9× entre as médias.
- Cesta média por continente: América do Norte US$ 14,86 (12 cidades), Oceania
  US$ 12,98 (6), Europa US$ 10,13 (41), América do Sul US$ 8,17 (9), Ásia US$ 8,10
  (43), África US$ 6,67 (11).
- Peso médio na cesta de 4 itens: ovos 33,7%, arroz 30,9%, pão 18,2%, leite 17,3%.
- Correlações de preço recalculadas: leite × pão 0,38; pão × ovos 0,78; leite × ovos
  0,35; leite × banana 0,86.
- Evolução da cesta média: US$ 9,35 (out/2025) → US$ 9,70 (mar/2026), +3,7% no
  período, com a ressalva de que a construção da série mensal não está documentada
  (coleta única em 2026-03-20).

![Ranking de cidades](figures/ranking_cidades.svg)
![Peso dos itens na cesta](figures/peso_itens_cesta.svg)

## Decisão recomendada

Usar o índice por cidade/região como régua de precificação regional e monitorar ovo e
arroz (juntos, ~65% do peso da cesta) ao acompanhar custo. Não aprovar combo ou
desconto com base neste projeto: bundling exige transações reais com custo/margem,
regras de associação validadas e teste controlado de impacto.

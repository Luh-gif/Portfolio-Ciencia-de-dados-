# Relatório corrigido: Segmentação de clientes (K-Means) — resultado e limites

**Responsável:** Lucas — analista júnior em dados, 5+ anos de administração/finanças/auditoria
**Projeto:** Segmentação de clientes sobre `data/raw/consumer_shopping_trends.csv`
**Detalhes, método e reprodução:** ver [`walkthrough.md`](walkthrough.md) e
[`analise_corrigida.py`](analise_corrigida.py); números em [`resultados/`](resultados/).

> **Nota de correção:** a versão anterior deste relatório afirmava personas nomeadas,
> "18% da base gera 42% do faturamento", recuperação de R$ 1,2M/ano, −15% de custos
> logísticos, +25% de ticket e economia de R$ 85 mil/mês. Nenhum desses números tinha
> conta salva e todos foram removidos. Este relatório só afirma o que o script
> reproduzível calculou.

## Resumo

Rodei K-Means sobre as 22 variáveis numéricas de 11.789 registros, escolhendo o número
de grupos por critério declarado (maior silhouette entre k=2..8, com cotovelo ao lado)
e testando estabilidade entre sementes. **A base não apresenta estrutura natural de
grupos**: o melhor silhouette é 0,035 (k=2; perto de zero = grupos sobrepostos), a
inércia cai sem cotovelo, e mudar a semente produz grupos sem relação com os anteriores
(ARI ≈ 0,001). As variáveis praticamente não se correlacionam entre si (correlação
média absoluta 0,006; máxima 0,025), e fonte/moeda da base não estão documentadas.
Portanto, **não há personas validadas neste projeto** e nenhuma ação de CRM deve ser
desenhada sobre estes grupos.

## Números com evidência

- 11.789 registros; 0 faltantes; 0 duplicados; 86,9% declaram preferir loja física,
  10,0% online, 3,1% híbrido.
- Escolha de k: silhouette de 0,027 a 0,035 para k=2..8 (máximo em k=2); em k=4, os
  grupos teriam ~25% cada — não existe grupo de 18%.
- Grupos do critério (k=2, nomes neutros): Grupo A com 5.878 registros (49,9%) e
  Grupo B com 5.911 (50,1%), separados praticamente só por familiaridade com
  tecnologia (mediana 8 contra 3); idade, renda e comportamento são quase iguais.
- Participação aproximada no gasto online (`avg_online_spend × monthly_online_orders`,
  aproximação declarada, não faturamento): Grupo A 49,0%, Grupo B 51,0% —
  proporcional ao tamanho, sem concentração.
- Não é RFV: não há recência nem transações na base.

![Escolha de k: cotovelo e silhouette](figures/escolha_k.svg)
![Tamanho dos grupos e participação no gasto aproximado](figures/tamanhos_e_gasto_aproximado.svg)

## Decisão recomendada

Não alocar campanha, desconto ou meta por segmento a partir desta base. Documentar a
origem dos dados e, para segmentar de verdade, usar dados transacionais da empresa
rodando o mesmo pipeline (critério de k + estabilidade + perfil em unidade real),
testando oferta por segmento com grupo de controle antes de prometer retorno.

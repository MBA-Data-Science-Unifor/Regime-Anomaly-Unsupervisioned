# Análise Exploratória

A EDA implementada está registrada em `artifacts/notebooks/01_EDA.ipynb`.

## Estrutura

1. contrato dos dados, qualidade e dicionário gerado;
2. análise univariada numérica, categórica e temporal;
3. relações entre variáveis com `Load_Type` excluído;
4. projeções PCA e t-SNE;
5. diagnósticos de assimetria, IQR, Spearman e dia-hora;
6. baselines de K-Means e GMM com três regimes;
7. sinais exploratórios do Isolation Forest e seu rastreamento pós-hoc por `Load_Type`;
8. justificativas para técnicas selecionadas e adiadas.

## Regras de interpretação

### Rótulos originais e perfis descobertos

`Load_Type` contém as três categorias fornecidas na base. Sua forte relação observada
com horário e calendário é compatível com faixas tarifárias; isso não demonstra como os
rótulos foram atribuídos nem que cada leitura tenha sido validada por uma pessoa. Uma
eventual regra definida por especialistas e aplicada automaticamente é uma possibilidade,
não uma informação confirmada pela análise.

Os clusters descrevem semelhanças entre medições elétricas e podem divergir de
`Load_Type`, pois respondem a outra pergunta. Os nomes “ocioso indutivo”, “ocioso
capacitivo” e “produção” são interpretações dos perfis e precisam de validação com a
equipe operacional e registros de produção ou manutenção. A base cobre uma instalação
em 2018, e a escolha de três grupos não garante que todos os estados operacionais
possíveis estejam representados; um grupo pode reunir situações distintas.

Na etapa posterior, uma regra de maioria baseada no calendário reproduziu cerca de 92%
dos rótulos de treino na própria amostra usada para construir a regra, evidência de
associação com o calendário, não uma avaliação independente ou prova de origem tarifária.

- `Load_Type` fornece apenas o número três e sua frequência descritiva;
- projeções não definem grupos;
- cotovelo, silhueta, AIC e BIC são diagnósticos, não seletores automáticos;
- extremos segundo o IQR não são equivalentes a anomalias;
- sinais do Isolation Forest não são incidentes confirmados;
- `Load_Type` pode ser cruzado apenas depois do ajuste para descrever a concentração dos
  sinais; ele não ajusta nem valida o detector.

## Saídas geradas

O notebook grava um dicionário de dados, resumos CSV e 21 figuras PNG em `artifacts`.
Essas saídas são deliberadamente ignoradas pelo Git e devem ser regeneradas localmente.
As impressões quantitativas estáveis estão resumidas em
[Descobertas iniciais](initial-findings.md).

A documentação publica versões compactas e reproduzíveis das figuras de correlação,
consumo mês–hora, diagnóstico do K-Means e rastreamento pós-hoc de sinais. Elas podem ser
regeneradas com:

    python scripts/generate_docs_figures.py

Cada figura é acompanhada de um limite de interpretação em
[Descobertas iniciais](initial-findings.md); as imagens são evidências, não provas
isoladas de causalidade ou validade de negócio.

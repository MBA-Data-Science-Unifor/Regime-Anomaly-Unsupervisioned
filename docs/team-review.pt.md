# Revisão da Equipe

Os notebooks documentam a seleção do modelo e a avaliação histórica. Os nomes dos
regimes e a utilidade dos alertas ainda precisam da revisão de pessoas familiarizadas
com a planta. Cada leitura cobre os 15 minutos encerrados no horário corrigido pelo
notebook 02.

## 1. Decisões para revisão da equipe do projeto

| # | Decisão usada nos notebooks 02–03 | Evidência apresentada | Pergunta para revisão |
| --- | --- | --- | --- |
| D1 | Mover cada leitura `00:00` que encerra o dia para a meia-noite seguinte | O notebook 02 mostra 365 saltos para trás na interpretação direta e uma série contínua de 15 minutos após a correção. | Confirmar a convenção de fim de intervalo da fonte. |
| D2 | Dividir cronologicamente: jan–ago / set–out / nov–dez | O notebook 02 registra 23.328 / 5.856 / 5.856 leituras. | Essa divisão histórica atende ao uso previsto? |
| D3 | Excluir calendário das variáveis principais de regime | Uma regra de maioria de calendário reproduz 92,3% dos rótulos de `Load_Type` no próprio treino; o notebook 03 compara separadamente os conjuntos elétrico e com calendário. | Os grupos principais devem descrever as medições elétricas? |
| D4 | Excluir CO₂ das variáveis de modelagem | A correlação de Pearson com o consumo no treino é 0,986; CO₂ tem oito valores distintos. | Mantê-lo disponível para descrever os grupos? |
| D5 | Transformar energia com `log1p` e fator de potência com `log1p(100 − PF)` | O notebook 02 registra assimetria do consumo de 1,142 antes e 0,429 depois. | Essas transformações servem para dados posteriores? |
| D6 | Preservar valores extremos | Encontrar leituras incomuns é objetivo do projeto; o notebook 02 não as remove. | Há erros de medição conhecidos que exigem tratamento específico? |
| D7 | Selecionar entre modelos elegíveis de três grupos pela silhueta na validação | O notebook 03 aplica ARI médio de bootstrap ≥ 0,80 e menor grupo ≥ 5%; K-Means elétrico tem silhueta 0,823 e ARI de bootstrap 0,999. | Esses critérios internos servem à análise pretendida? |
| D8 | Definir o limiar de alerta bruto no percentil 99 dos escores de validação | O notebook 03 registra 59 alertas brutos na validação e 49 no teste histórico. | Qual volume de revisão a operação consegue atender? |
| D9 | Usar hora e situação da semana na referência de calendário | O notebook 03 omite mês nessa referência porque novembro e dezembro não aparecem no treino; registra ARI 0,494 para ela no teste. | Esse desvio da referência proposta é aceitável? |

Essas decisões descrevem a análise publicada; os notebooks não registram aprovação
formal da planta.

## 2. Nomes dos regimes para revisão com a planta

O notebook 03 atribui nomes a partir dos **perfis elétricos do treino**. As medianas
apresentadas são:

| Nome proposto | Consumo | Perfil elétrico |
| --- | ---: | --- |
| Ocioso indutivo | 3,20 kWh | 4,61 kVarh de energia reativa atrasada; fator de potência atrasado de 59,75% |
| Ocioso capacitivo | 3,92 kWh | 16,96 kVarh de energia reativa adiantada; fator de potência adiantado de 21,58% |
| Produção | 60,66 kWh | 28,69 kVarh de energia reativa atrasada; fator de potência atrasado de 91,84% |

Os nomes descrevem perfis medidos. Os notebooks não identificam estados de equipamentos
nem estabelecem a causa da energia reativa adiantada.

**Perguntas para a equipe da planta**

1. Os três nomes correspondem aos estados reais de operação?
2. A energia reativa adiantada está relacionada a equipamentos de compensação ou a outro processo?
3. Os padrões diários e semanais mostrados nos notebooks 01 e 03 correspondem à programação da planta?
4. Quais termos devem aparecer nos relatórios operacionais?

## 3. Triagem de alertas pela operação

O notebook 03 calibra o limiar do Isolation Forest em 0,6247 na validação. Seu filtro
marca uma fronteira quando o regime previsto de uma leitura difere do de uma vizinha.
As contagens apresentadas são:

| Período | Alertas brutos | Alertas após o filtro de fronteira | Alertas brutos em fronteiras |
| --- | ---: | ---: | ---: |
| Validação | 59 | 7 | 52 |
| Teste histórico | 49 | 5 | 44 |

A concentração dos alertas em fronteiras na validação é 9,5 vezes a participação das
leituras em fronteira, o que ativou a regra do filtro no notebook 03. Isso mostra uma
associação com mudanças de regime previsto; não estabelece que sejam eventos rotineiros
nem que o filtro seja seguro. O notebook também registra que 40,7% dos alertas brutos
da validação compartilham dia da semana e horário com alertas de pelo menos três
semanas distintas. A recorrência, por si só, não identifica a causa.

**Revisão proposta:** examinar alertas mantidos e suprimidos pelo filtro, registrar
se cada um corresponde a rotina, incidente relevante ou situação incerta e revisar
uma amostra de leituras sem alerta. É preciso ouvir a planta antes de estimar a
qualidade da detecção de falhas ou escolher uma taxa operacional de alertas. Os campos
publicados `is_anomaly_raw` e `anomaly_score` preservam os sinais sem filtro para essa
revisão.

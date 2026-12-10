# Implementação

O dashboard Streamlit é uma demonstração com dados históricos, não uma conexão com
sensores em tempo real. A navegação lateral oferece **Apresentação do projeto**,
**Visão geral**, **Cenários** e **Artefatos**. A visão geral reúne dados e descobertas,
modelos e avaliação, consumo e regimes, e leituras e alertas. O filtro de período das
visualizações históricas não altera os modelos nem as métricas publicadas.

**Modelos e avaliação** apresenta K-Means, Isolation Forest e a classificação
supervisionada de `Load_Type` pelo KNN. A aplicação direta do pacote não supervisionado
a um CSV fica nessa seção. O KNN também é usado no replay quando seu artefato está
disponível. Nenhum deles é reajustado durante o uso do painel.

**Artefatos** identifica a origem de cada arquivo e compara seu SHA-256 com o
manifesto. Arquivos ausentes, divergentes ou com proveniência conflitante não são
consumidos pelas seções dependentes; quando não há entrada no manifesto, a interface
avisa que a integridade não foi verificada. A preparação vem de `preprocessing.json`
e `prepared_dataset.csv` do notebook 02; métricas, resultados e modelo vêm do notebook
03. Arquivos sem referência no manifesto podem ser usados com aviso de integridade não
verificada; divergências e ausência de artefatos necessários impedem as funções afetadas.

## Laboratório de cenários

O laboratório responde: **como os modelos publicados reagiriam se as leituras de um
período fossem diferentes?** Ele compara uma série de referência com outra após
alterações proporcionais, calcula novamente regimes e escores e reproduz a evolução no
tempo. As alterações não modificam os dados ou modelos publicados. Uma combinação
artificial pode não ser fisicamente possível; cenários não são exemplos confirmados
de falha nem medem a precisão do detector.

### 1. Escolha a fonte das leituras

| Fonte | Funcionamento | Uso e limite |
| --- | --- | --- |
| **Gerar série sintética (NumPy)** | Para cada horário, sorteia um perfil elétrico da base histórica e adiciona pequeno ruído ao consumo e à reativa adiantada. As datas escolhidas determinam o calendário; a semente torna o sorteio reproduzível. | Explorar sensibilidade e calendário. São dados artificiais derivados de 2018, mesmo que as datas pertençam a outro ano; não comprovam generalização real. |
| **CSV histórico** | Valida um arquivo no layout UCI original ou com nomes `snake_case`, prepara o calendário e aplica os modelos existentes sem reajuste. As leituras devem ser consecutivas, em intervalos de 15 minutos. | Explorar dados externos reais; a avaliação de falhas ainda exige rótulos independentes. O arquivo deve atender às validações de valores, datas e categorias. |
| **Validação histórica (2018)** | Usa leituras da partição de validação, de setembro e outubro de 2018. | Comparar alterações com uma sequência histórica conhecida. O resultado modificado é hipotético e essa partição já foi usada no desenvolvimento. |

Na série sintética, as leituras são sorteadas por horário, e não construídas a partir
de uma sequência real de outro ano; não se deve inferir que sua continuidade ou suas
combinações reproduzam perfeitamente a operação. A fonte sintética não fornece os
rótulos originais de `Load_Type`.

### 2. Defina as alterações

Escolha o período e informe os percentuais abaixo. Uma variação é aplicada a todas as
leituras selecionadas, não apenas a um único instante. O aplicativo também considera
uma leitura vizinha em cada extremidade, quando disponível, para calcular fronteiras.

| Controle | Exemplo | Interpretação |
| --- | --- | --- |
| Variação no consumo | `+20%`: 10 passa a 12 kWh | Altera a energia ativa de cada leitura. |
| Variação na reativa adiantada | `+50%`: 10 passa a 15 kVarh | Altera a energia reativa associada ao comportamento adiantado. Um valor zero permanece zero. |
| Variação no fator atrasado | `-20%`: 80% passa a 64% | Variação relativa, não em pontos percentuais; o resultado é limitado entre 0% e 100%. |

Valores de energia são limitados a zero ou acima. O controle inicial de consumo é
`+20%`; defina os três controles em `0%` para reproduzir a fonte sem alterações.
**Resolução da animação** controla a quantidade aproximada de quadros e a velocidade
de visualização, sem alterar os cálculos por leitura. Depois clique em **Carregar dados
para simulação**.

### 3. Leia os indicadores e gráficos

| Saída | Leitura correta |
| --- | --- |
| Leituras simuladas | Quantidade de registros processados no período. |
| Alertas brutos | Leituras cujo escore simulado atingiu ou ultrapassou o limiar publicado. |
| Alertas após filtro | Alertas brutos mantidos após a supressão dos que estão em fronteiras de regime. O filtro pode suprimir eventos relevantes. |
| Maior mudança de escore | Maior diferença **absoluta** entre o escore simulado e o de referência; o indicador não informa a direção da mudança. |

O gráfico de **consumo** compara série base e simulada; os marcadores mostram alertas
mantidos. O gráfico de **escore de anomalia** compara os escores e mostra o limiar.
Escore maior indica maior atipicidade para o modelo, não probabilidade de falha. O
gráfico de **regimes previstos** posiciona cada leitura pelo consumo e reativa
adiantada; é apenas uma projeção em duas variáveis, enquanto o modelo usa outras
medidas elétricas. O **resumo por regime** conta leituras e alertas mantidos, incluindo
tipo de carga de referência ou previsto quando disponíveis.

Os indicadores acima do replay consideram todo o período; gráficos e tabela acumulam
as leituras até a posição escolhida na animação. O KNN, quando disponível, prevê
`Load_Type` a partir das leituras simuladas. Rótulos originais eventualmente presentes
no CSV são mostrados separadamente e não são recalculados após as alterações: a
comparação é descritiva. O botão **Baixar replay em CSV** permite examinar valores
base e simulados, regimes, escores, fronteiras e alertas por leitura.

### Exemplo guiado

1. Selecione **Validação histórica (2018)** e um período curto.
2. Use `0%` nos três campos e execute para observar a referência.
3. Mantenha o período e altere apenas o consumo para `+20%`; execute novamente.
4. Compare consumo, escores, regimes e alertas. Depois volte o consumo a `0%` e altere
   outra variável para investigar sua influência.

O módulo de cenários também contém testes pontuais nomeados, como “Consumo elevado” e
“Estresse combinado intenso”, registrados na revisão retrospectiva. Eles alteram uma leitura
específica e **não são opções separadas da interface atual**. Consulte
[Avaliação](evaluation.md) para os resultados e os limites desses testes.

## Componentes

| Componente | Responsabilidade |
| --- | --- |
| artifacts/notebooks | registro da análise; os notebooks 02–03 preparam, avaliam e publicam |
| src/regime_anomaly | código reutilizável compartilhado pelos notebooks e pela inferência (`preprocessing`, `modeling`, `artifacts`) |
| artifacts | contrato local de publicação dos artefatos gerados |
| src/app.py | dashboard histórico, inferência e simulações sem readequação dos modelos |
| docs | metodologia, evidências, decisões e limitações |
| tests | verificações de pré-processamento, pacote do modelo, manifesto e traduções |

## Política de artefatos

Parte dos dados e artefatos é versionada e outros arquivos são gerados localmente ou
ignorados pelo Git; consulte o estado do repositório e `.gitignore` para cada arquivo.
`metadata/manifest.json` registra o tamanho, o hash SHA-256, o
identificador UCI, o DOI e a licença do arquivo bruto, o hash SHA-256 de cada artefato
publicado e os passos de reprodução.

O Streamlit não treina nem reescreve artefatos analíticos. Ele permanece utilizável em
modo informativo quando artefatos opcionais estiverem ausentes e usa os resultados
publicados em `data/processed/analysis_results.csv`.

O dashboard apresenta resultados históricos como simulação de monitoramento; alertas são
suporte à investigação operacional, não diagnóstico de falha ou previsão de manutenção.

## Execução

Para apresentar o painel após clonar o repositório, com Python 3.12+ e `uv`:

    uv sync --locked --no-dev
    uv run --no-dev streamlit run src/app.py

O CSV bruto, os resultados, o manifesto e os modelos necessários já estão versionados.
Para ler a documentação localmente, em outro terminal:

    uv sync --locked --no-dev --group docs
    uv run --no-dev --group docs invoke docs

Abra o endereço exibido pelo MkDocs (por padrão, `http://127.0.0.1:8000/`).
Para reproduzir a análise ou trabalhar na documentação e nos testes, opcionalmente:

    uv sync --locked --group analysis --group docs --group test
    uv run invoke notebooks                 # 01 a 03 em ordem; --start 03_Modeling para retomar
    uv run regime-analysis                  # compara os artefatos com o manifesto
    uv run invoke docs --build --strict
    uv run pytest

O `regime-analysis` termina com status 1 quando um artefato registrado está ausente ou
seu hash difere, de modo que pode proteger uma etapa de implantação.

## Ainda não definido

O monitoramento e o retreinamento dependem da revisão pendente da equipe (consulte
[Situação](status.md)): a taxa de alertas e os nomes dos regimes precisam ser confirmados
antes que limiares de desvio ou um calendário de retreinamento façam sentido.

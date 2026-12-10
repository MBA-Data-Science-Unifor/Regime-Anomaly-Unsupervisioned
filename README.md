# Steel Industry Energy Consumption — Regimes e Anomalias

Projeto de análise não supervisionada do consumo energético de uma indústria siderúrgica
sul-coreana. O objetivo é investigar três regimes operacionais, definidos pela cardinalidade
de `Load_Type`, e sinalizar observações incomuns sem usar os rótulos para treinar os modelos.

## Base de dados

A fonte é o conjunto
[Steel Industry Energy Consumption](https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption),
publicado no UCI Machine Learning Repository. Uma cópia do CSV bruto é versionada no
repositório, para que os notebooks possam ser executados logo após o clone:

```text
artifacts/data/raw/Steel_industry_data.csv
```

A base contém 35.040 medições de 2018 em intervalos de 15 minutos, 11 colunas e
três níveis de carga: `Light_Load`, `Medium_Load` e `Maximum_Load`.

**Como interpretar os perfis:** `Load_Type` apresenta forte relação com o calendário,
compatível com faixas tarifárias; a análise não comprova como os rótulos foram criados
nem se cada leitura recebeu validação humana. Os regimes descobertos pelos modelos
descrevem semelhanças entre medições elétricas e não equivalem automaticamente a essas
categorias. Seus nomes são hipóteses que precisam de validação pela equipe operacional.
As medições de uma instalação em 2018 e a escolha de três grupos não garantem a cobertura
de todos os estados possíveis da operação.

## Estado atual

- EDA (`01_EDA.ipynb`), pré-processamento (`02_preprocessing.ipynb`) e modelagem (`03_Modeling.ipynb`) implementados e
  executáveis em sequência;
- modelo selecionado por protocolo fixado antes dos resultados: **K-Means com três
  regimes** usando só variáveis elétricas — ocioso indutivo, ocioso capacitivo e produção;
- **Isolation Forest** com limiar de 1% calibrado na validação; na v1.1, alertas em trocas de regime são suprimidos (49 → 5 alertas no teste);
- avaliação em nov–dez após a seleção do modelo; a EDA anterior incluiu todo o ano,
  portanto o teste não constitui uma avaliação plenamente independente. A concordância com `Load_Type` é moderada
  (ARI 0,34) porque `Load_Type` segue uma tabela tarifária por horário, não o estado
  elétrico;
- modelo, métricas, resultados e manifesto de integridade publicados em `artifacts/`;
- **análise e protótipo concluídos**; a aprovação das decisões, os nomes dos regimes e a triagem dos alertas seguem pendentes de validação operacional, organizada na página [Revisão da equipe](docs/team-review.pt.md).
- experimento supervisionado separado de KNN para `Load_Type`: F1 macro de 0,919 na
  validação e 0,593 no teste histórico, com calendário; os resultados exigem investigação
  da diferença entre períodos;
- dashboard Streamlit organizado em quatro seções: **Apresentação do projeto**, **Visão Geral**,
  **Cenários** e **Artefatos**. A Visão Geral reúne os dados, resultados dos modelos,
  o monitoramento temporal e a triagem de alertas; o painel lê os resultados publicados,
  aceita teste por CSV e oferece cenários sintéticos para investigar a sensibilidade dos alertas;

O dashboard usa a barra lateral para navegar entre quatro seções. **Apresentação do projeto** introduz o
problema, os objetivos e o escopo. **Visão Geral** reúne os dados, dicionários, descobertas,
resultados dos modelos, monitoramento e triagem dos alertas em subseções separadas; o filtro
de período aparece nas visualizações históricas. A aplicação direta do modelo a CSV fica
em **Modelos e avaliação**. **Cenários** permite simulações; **Artefatos** explica os arquivos e sua integridade. As simulações
não são falhas confirmadas.

## Equipe

- Alexandre Franco — Analista de dados e modelagem
- Caio Cunha Franco — Engenheiro de IA
- Rodrigo Franco — Engenheiro de dados

## Notebooks

1. `01_EDA.ipynb`: qualidade, distribuições, relações, PCA, t-SNE e baselines não supervisionados;
2. `02_preprocessing.ipynb`: qualidade dos dados e protocolo publicado — correção de timestamps, partição treino / validação / teste, conjuntos de variáveis e transformações;
3. `03_Modeling.ipynb`: seleciona os regimes, calibra o detector de anomalias, publica a versão v1.1 e avalia um KNN supervisionado para `Load_Type`;

O notebook 03 compara também a concordância dos agrupamentos com `Load_Type` após o
ajuste, sem utilizar o rótulo para treinar os modelos não supervisionados.

## Artefatos e versionamento

### Arquivos disponíveis após o clone

O Git inclui o CSV bruto e o conjunto necessário para apresentar o dashboard:
`analysis_results.csv`, `prepared_dataset.csv`, `preprocessing.json`,
`final_metrics.json`, `manifest.json`, `final_model.joblib` e
`supervised_load_type.joblib`, nos respectivos diretórios de `artifacts/`.
Assim, não é preciso baixar dados nem executar os notebooks para abrir o painel.
O `.gitignore` exclui tabelas, imagens e saídas intermediárias regeneráveis.

Ao executar o EDA, são produzidos localmente:

- `artifacts/data/processed/dicionario_dados.csv`;
- tabelas exploratórias em `artifacts/tables/`;
- gráficos PNG em `artifacts/images/`.

O dashboard de monitoramento consome os artefatos publicados pelo notebook 03:

- `artifacts/data/processed/analysis_results.csv`, com a série temporal enriquecida
  (medições, `regime_name`, `anomaly_score`, `is_anomaly_raw`, `regime_boundary` e
  `is_anomaly`);
- `artifacts/metadata/final_metrics.json`, com métricas congeladas;
- o modelo serializado em `artifacts/models/final_model.joblib`.

Os nomes de coluna publicados são convertidos para os nomes canônicos do dashboard em
`src/regime_anomaly/dashboard.py` (`COLUMN_ALIASES`). Estado e motivo do alerta
(`alert_severity`, `alert_reason`) ainda não são publicados; até lá, o dashboard marca
como "Atenção" as leituras com `is_anomaly`.

## Ambiente e execução

Requer Python 3.12 ou superior e [uv](https://docs.astral.sh/uv/).
No diretório do projeto, execute:

```bash
uv sync --locked --no-dev
uv run --no-dev streamlit run src/app.py
```

O Streamlit exibirá o endereço local do painel. Os dados e modelos publicados já estão
no clone; este é o fluxo suficiente para a apresentação.

Para ler a documentação em um servidor local, execute em outro terminal:

```bash
uv sync --locked --no-dev --group docs
uv run --no-dev --group docs invoke docs
```

Abra o endereço exibido pelo MkDocs (por padrão, `http://127.0.0.1:8000/`).

### Reproduzir ou desenvolver a análise (opcional)

O CSV bruto já está disponível em `artifacts/data/raw/Steel_industry_data.csv`. Caso
precise restaurá-lo, baixe `Steel_industry_data.csv` da
[UCI](https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption) e
mantenha esse mesmo nome e caminho. O projeto nunca baixa o arquivo automaticamente.

```bash
uv sync --locked --group analysis --group docs --group test
uv run invoke notebooks          # executa 01 a 03 em ordem e regenera os artefatos
uv run regime-analysis           # confere os artefatos contra o manifesto (SHA-256)
uv run invoke docs --build --strict
uv run pytest
```

Para retomar a partir de um notebook: `uv run invoke notebooks --start 03_Modeling`.
O `requirements.txt` é exportado do `uv.lock` (`uv export`) para quem usa `pip`.

A aplicação Streamlit apenas consome artefatos aprovados; treinamento não faz parte
do processo web. Ela reproduz resultados históricos publicados como uma simulação de
monitoramento e verifica alterações nos artefatos a cada 30 segundos enquanto a página
está aberta. O botão de atualização manual continua disponível. A configuração nativa
fica em `.streamlit/config.toml` e ativa a atualização ao salvar código em desenvolvimento.
Essas atualizações não executam os notebooks nem buscam dados novos. Alertas
indicam comportamento atípico para investigação operacional: não são diagnósticos de
falha, previsões de manutenção ou ordens de serviço.

A classificação supervisionada de `Load_Type` é uma comparação separada e não substitui
a segmentação e a detecção de anomalias não supervisionadas. Ela usa medições do mesmo
intervalo e classifica após a leitura, sem prever antecipadamente o consumo.

## Documentação

A documentação MkDocs descreve o problema, a origem dos dados, a metodologia,
as impressões iniciais, as decisões adiadas e os critérios de avaliação.

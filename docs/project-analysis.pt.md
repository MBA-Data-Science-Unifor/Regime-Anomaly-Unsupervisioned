# Estrutura do Projeto

## Fluxo de trabalho

    artifacts/data/raw/Steel_industry_data.csv
            ↓
    01_EDA.ipynb
            ↓
    02_preprocessing.ipynb
            ↓
    03_Modeling.ipynb
            ↓
    artifacts/{data/processed,tables,images,models,metadata}
            ↓
    MkDocs e Streamlit

## Contrato de publicação

| Caminho | Conteúdo | Política no Git |
| --- | --- | --- |
| artifacts/data/raw | fonte local da UCI | CSV bruto versionado |
| artifacts/data/processed | dicionários e dados preparados | `prepared_dataset.csv` e `analysis_results.csv` versionados; demais saídas locais |
| artifacts/tables | tabelas analíticas geradas | saídas locais ignoradas |
| artifacts/images | figuras geradas | saídas locais ignoradas |
| artifacts/models | `ModelBundle` e modelo supervisionado serializados | os dois arquivos `.joblib` publicados são versionados |
| artifacts/metadata | métricas, pré-processamento e manifesto | `final_metrics.json`, `preprocessing.json` e `manifest.json` versionados |
| artifacts/notebooks | investigação reproduzível | versionado com saídas, para que os resultados possam ser lidos sem reexecução |

A lógica reutilizável compartilhada pelos notebooks e pela inferência está em
`src/regime_anomaly`. O snapshot versionado sustenta o painel; tabelas e figuras
exploratórias podem ser regeneradas pelos notebooks.

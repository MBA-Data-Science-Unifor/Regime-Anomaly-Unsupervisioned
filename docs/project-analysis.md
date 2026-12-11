# Project Structure

## Workflow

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
    MkDocs and Streamlit

## Publication contract

| Path | Contents | Git policy |
| --- | --- | --- |
| artifacts/data/raw | local UCI source | raw CSV tracked |
| artifacts/data/processed | dictionaries and prepared data | `prepared_dataset.csv` and `analysis_results.csv` tracked; other outputs local |
| artifacts/tables | generated analytical tables | local outputs ignored |
| artifacts/images | generated figures | local outputs ignored |
| artifacts/models | serialized `ModelBundle` and supervised model | both published `.joblib` files tracked |
| artifacts/metadata | metrics, preprocessing record and manifest | `final_metrics.json`, `preprocessing.json` and `manifest.json` tracked |
| artifacts/notebooks | reproducible investigation | versioned with outputs, so results read without re-running |

Reusable logic shared by the notebooks and inference lives in `src/regime_anomaly`.
The tracked snapshot supports the dashboard; exploratory tables and figures can be
regenerated from the notebooks.

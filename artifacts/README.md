# Generated artifacts

## Production snapshot

The versioned runtime allowlist is: `data/processed/analysis_results.csv`,
`data/processed/prepared_dataset.csv`, `metadata/preprocessing.json`,
`metadata/final_metrics.json`, `metadata/manifest.json`, and
`models/final_model.joblib`, and `models/supervised_load_type.joblib`. Streamlit reads this complete set; the final model also
enables the published-model integration test. Other generated files remain ignored.

Notebook 03 also publishes `models/supervised_load_type.joblib` for experimental
comparison in replay. It contains the training-fitted preprocessing and the KNN
selected on validation; the manifest records its hash. The original `Load_Type`
labels remain distinct from predictions and are not features of the regime model.

This directory is the publication boundary between notebooks, reusable code, MkDocs,
and Streamlit.

| Path | Purpose |
| --- | --- |
| `data/raw/` | local UCI CSV; never modified by notebooks |
| `data/processed/` | generated data dictionary, prepared dataset, and published analysis results |
| `tables/` | generated exploratory, modeling, and review summaries |
| `images/` | generated PNG figures |
| `models/` | serialized `final_model.joblib` (`ModelBundle`) and experimental `supervised_load_type.joblib` |
| `metadata/` | preprocessing metadata, final metrics, hashes, parameters, and manifest |

The raw CSV and runtime snapshot listed above are tracked in Git, so the dashboard
can run after dependency installation. Other generated outputs are ignored.
Run notebooks 01–03 only to reproduce the analysis. Notebook 03 is the publication step: it writes
the final model, metrics, results, and integrity manifest. Retrospective findings and
pending operational decisions are documented in `docs/`.

Do not train models from Streamlit. The application must consume approved artifacts
read-only and remain usable when optional artifacts are absent.


# Project Status

| Item | State |
| --- | --- |
| Steel Industry raw dataset | available locally |
| EDA notebook | complete |
| Preparation notebook | 02 (exploratory summary and published protocol); protocol applied; formal approval pending |
| Preprocessing module | `preprocessing.py` with tests |
| Modeling notebook | base-model selection and historical evaluation recorded; transition filter assessed afterward |
| Selected model | K-Means, three regimes, electrical features only |
| Anomaly detector | Isolation Forest, 99th-percentile score threshold calibrated on validation |
| Transition filter | v1.1: alerts on regime boundaries suppressed (59 → 7 on validation) |
| Temporal evaluation | complete on November–December; earlier EDA covered the full year |
| Serialized bundle | `final_model.joblib` with `ModelBundle.predict` and tests |
| Integrity manifest | `metadata/manifest.json` with SHA-256 per artifact and raw-data provenance; checked by `uv run regime-analysis` |
| Supervised classification | KNN in notebook 03; macro F1 of 0.919 on validation and 0.593 on historical test |
| Reproduction | `uv run invoke notebooks` runs 01–03 in order |
| Streamlit | historical results and model application documented in [Implementation](implementation.md) |
| MkDocs | documentation of the notebook results and their limitations |

## Pending

The notebook analysis is published. The following reviews remain open; see
[Team Review](team-review.md) for the evidence and proposed questions.

1. **Project team review** of methodological decisions D1–D9;
2. **Plant staff review** of the three proposed regime names and the source of leading
   reactive energy;
3. **Operations review** of retained and suppressed alerts, plus a sample of readings
   without alerts, before judging the transition filter or detection quality;
4. expand individual contributions if needed; the reported roles are in the
   [project history](project-history.md#team-and-responsibilities).

## Resolved

- **Timestamp convention.** Notebook 01 documents the source's day-closing reading;
  notebook 02 corrects its timestamp before the chronological split.

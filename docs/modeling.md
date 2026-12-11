# Modeling

Modeling is implemented in `artifacts/notebooks/03_Modeling.ipynb`; the code that must
match between the notebook and inference lives in `src/regime_anomaly/modeling.py`.

## What each method establishes

| Method | Question | Result and limit |
| --- | --- | --- |
| K-Means | Which readings have similar electrical profiles? | Selected for three regimes; silhouette 0.823 on validation and 0.768 on test. Geometry does not validate the operational names. |
| GMM | Does a probabilistic mixture describe the groups? | Diagonal and full covariance each had validation silhouette 0.758 with electrical features, below K-Means. |
| Isolation Forest | Which readings are most unusual? | Its threshold was set at the 99th percentile of validation scores. Without fault labels, fault precision cannot be measured. |
| Supervised KNN | Which original `Load_Type` category matches a reading? | With calendar features and 15 neighbors, macro F1 was 0.919 on validation and 0.593 on test. This does not identify faults. |

PCA and t-SNE were used for exploratory visualization, not as published regime or
anomaly models. The EDA silhouette of 0.449 uses another feature space and sample,
so it is not directly comparable to the later modeling silhouette of 0.823. See
[Evaluation](evaluation.md) for the reported metrics and their limits.

## Modeling protocol

- **Data:** train January–August, validation September–October, test November–December.
  The published preprocessors and models are fitted on train. A separate stability
  diagnostic also refits candidates on validation to measure temporal agreement.
- **Regime candidates (three groups):** K-Means (`n_init=20`), GMM with diagonal
  covariance and GMM with full covariance (`n_init=5`), each on the `regime` feature set
  (primary) and on `regime_with_calendar` (sensitivity).
- **Evidence on validation:** silhouette, Davies–Bouldin, Calinski–Harabasz, smallest
  group share, seed stability (5 seeds), stability across 10 bootstraps by day, and
  temporal stability (agreement with a model refitted on validation).
- **Selection rule:** among `regime` candidates, eligible if mean bootstrap ARI ≥ 0.80
  and smallest group ≥ 5%; the highest validation silhouette wins.
- **Anomalies:** Isolation Forest on the `anomaly` feature set. Operating assumption:
  1% of readings flagged; the threshold is the 99th percentile of validation scores and
  is not refitted on test.

## Comparison on validation

![Regime candidate comparison in notebook 03](assets/images/notebook-03-model-comparison.png)

*Figure — Candidate comparison, stored output from notebook 03. Read the metrics alongside the table and protocol below.*

| Feature set | Candidate | Silhouette | Bootstrap ARI | Temporal ARI |
| --- | --- | --- | --- | --- |
| regime | **kmeans** | **0.823** | **0.999** | **0.999** |
| regime | gmm_diag | 0.758 | 1.000 | 0.841 |
| regime | gmm_full | 0.758 | 1.000 | 0.836 |
| regime_with_calendar | kmeans | 0.384 | 0.998 | 0.995 |
| regime_with_calendar | gmm_diag | 0.347 | 0.664 | 0.875 |
| regime_with_calendar | gmm_full | 0.288 | 0.496 | 0.416 |

With calendar inputs, the GMMs show lower bootstrap agreement (ARI 0.664 and 0.496).
The silhouettes are also lower, but the feature sets have 5 and 10 dimensions, so
their values are not directly comparable. The selection rule compares candidates
within the primary `regime` set; K-Means has the highest validation silhouette among
its eligible candidates. Silhouette can favour compact groups such as those produced
by K-Means.

## Selected regimes

Regimes are named by electrical signature (`order_by_profile`), not by usage rank,
because the two idle regimes have almost the same usage.

| Regime | Median usage | Electrical signature |
| --- | --- | --- |
| idle, inductive | ~3.2 kWh | lagging reactive energy, lagging PF ~60% |
| idle, capacitive | ~3.9 kWh | **leading** reactive energy, leading PF ~22% |
| production | ~61 kWh | lagging PF ~92% |

The capacitive profile is compatible with reactive-power compensation during periods
of lower load. The measurements alone do not confirm which equipment was operating.

## Serialized bundle

`artifacts/models/final_model.joblib` stores a `ModelBundle` with both fitted
preprocessors, the regime model, the regime naming map, the Isolation Forest, the
validation threshold, the `transition_filter` flag (on since v1.1, see
[Evaluation](evaluation.md#transition-filter-model-v11)), and metadata (data hash,
versions, selection reason).
`ModelBundle.predict` accepts a snake_case frame in the UCI layout and ignores
`Load_Type` if present. It returns `is_anomaly_raw` (score above threshold),
`regime_boundary` (computed in chronological order from `timestamp` or `date`, never
across gaps) and `is_anomaly` (raw flag, minus boundaries when the filter is on).

## Next anomaly comparison

The published Isolation Forest uses the `anomaly` contextual feature set and a threshold
calibrated to the top 1% of validation scores (0.6247), rather than a fixed
`contamination` parameter. Notebook 01 does not report alert rates by `Load_Type` for
its exploratory detector. A future comparison may test alternative contextual scoring;
it would need a protocol fixed before examining evaluation results.

Notebook 03 also evaluates a separate supervised KNN classifier for `Load_Type`, using
the temporal split. It classifies a reading after its measurements are available. It
does not turn `Load_Type` into a failure label or validate anomaly detection; see
[Evaluation](evaluation.md) for its validation and test results.

## Deferred candidates

DBSCAN/HDBSCAN, hierarchical clustering, K-Medoids, spectral clustering, SOM, UMAP,
autoencoders, LOF, One-Class SVM, and robust covariance remain documented alternatives.
They were not fitted or evaluated in notebook 03; the selected K-Means met the
stated selection criteria among the candidates that were evaluated.

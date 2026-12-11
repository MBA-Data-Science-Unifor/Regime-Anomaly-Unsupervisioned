# Initial Findings

!!! warning "Exploratory evidence"
    These observations come from the current EDA and regenerated local artifacts.
    They are not frozen evaluation results or production recommendations.

## Dataset profile

- 35,040 measurements and 11 columns;
- no missing or exact duplicate rows;
- 15-minute frequency across 2018;
- 25,056 weekday and 9,984 weekend observations;
- Load_Type counts: 18,072 Light_Load, 9,696 Medium_Load, and 7,272 Maximum_Load.

## Distribution impressions

Usage, lagging reactive energy, leading reactive energy, and CO2 are right-skewed.
Leading power factor is strongly left-skewed. The IQR rule marks about 23.8% of leading
power-factor observations and 22.1% of leading reactive-energy observations as extreme;
this reflects distribution shape and must not be interpreted as the same thing as an
operational anomaly.

## Relationship impressions

The current Spearman diagnostics show:

- strong positive association between Usage_kWh and CO2, approximately 0.88;
- positive association between usage and lagging reactive energy, approximately 0.64;
- strong inverse association between leading reactive energy and leading power factor,
  approximately -0.97;
- clear hour-of-day and weekday/weekend structure in mean consumption.

These relationships motivate scaling, redundancy checks, and temporal stability tests.

![Pearson correlation matrix for the numerical electrical variables](assets/images/correlation-matrix.png)

*Figure 1 — Pearson correlation calculated from the raw numerical variables, with
`Load_Type` excluded. It supports the redundancy warning for consumption and CO2 and
the strong inverse relationship between leading reactive energy and leading power
factor; correlation does not imply causation.*

![Mean energy consumption by month and hour](assets/images/consumption-month-hour.png)

*Figure 2 — Mean `Usage_kWh` by month and hour. The repeated morning and afternoon
blocks support the temporal-pattern impression, while the heatmap alone cannot identify
their operational cause.*

## Multivariate impressions

The first two PCA components explain approximately 73.4% of transformed-space variance.
PCA and t-SNE show structured regions, but projections do not prove the existence or
business meaning of clusters.

For K-Means diagnostics on a reproducible sample, K=3 has the highest tested silhouette,
approximately 0.449. This supports continued investigation but is not external
validation. The notebook exports cluster sizes to a local CSV but does not display them
in its stored output.

![Elbow and silhouette diagnostics for K-Means](assets/images/kmeans-diagnostics.png)

*Figure 3 — Stored K-Means diagnostics from notebook 01. K=3 is both the problem
hypothesis and the highest silhouette among K=2…8 in this execution; this supports a
plausible segmentation, not equivalence with the external `Load_Type` categories.*

For the GMM diagnostic, BIC continues improving through eight tested components while
the problem-constrained model remains fixed at three. This does not establish eight
operational regimes or explain why the fit improves.

Isolation Forest flags 701 observations under an assumed contamination rate of 2%.
Those records are investigation candidates, not confirmed faults.

Notebook 01 does not report alert rates by `Load_Type`. Its global Isolation Forest
baseline is separate from the contextual model calibrated in notebook 03; neither has
fault labels that would establish detection accuracy.

## Next checks

These checks were addressed in [Data Preparation](data-preparation.md),
[Modeling](modeling.md) and [Evaluation](evaluation.md).

- reproduce preparation outside the EDA notebook;
- measure cluster stability under resampling and time splits;
- test sensitivity to feature groups and transformations;
- define a frozen external-evaluation protocol;
- resolve the CO2 unit wording;
- avoid turning exploratory labels into supervised training prematurely.

## Evidence by notebook

| Notebook | Evidence currently available | Interpretation status |
| --- | --- | --- |
| `01_EDA.ipynb` | data audit, distributions, calendar profiles, correlations, PCA/t-SNE, K-Means, GMM, and Isolation Forest | exploratory |
| `02_preprocessing.ipynb` | data quality, temporal protocol, transformations, and exported artifacts | protocol documented; decisions pending team approval |
| `03_Modeling.ipynb` | candidate comparison, final evaluation, anomaly detection, and transition filter v1.1 | published model result |

The stored EDA execution also reports no duplicated timestamps, a constant 15-minute
interval, and recurring activity peaks around 9–11 a.m. and 2–5 p.m. Weekday medians
are 7.60 kWh for consumption and 5.80 kVarh for lagging reactive energy, compared with
3.46 kWh and 3.02 kVarh on weekends. These are descriptive operating patterns, not
causal explanations.

## Preparation documented in notebook 02

Notebook 02 records timestamp repair, the chronological train/validation/test split,
redundancy analysis, and feature transformations. Notebook 03 compares regime
configurations and selects the final model. See [Data Preparation](data-preparation.md)
and [Modeling](modeling.md).

## Published modeling result

`03_Modeling.ipynb` selects K-Means on electrical features, calibrates the Isolation
Forest on validation, evaluates the frozen November–December test period, and publishes
model v1.1. Test silhouette is 0.768; the transition filter reduces test alerts from 49
to 5 while preserving `is_anomaly_raw` for audit. See [Modeling](modeling.md) and
[Evaluation](evaluation.md) for the complete protocol.


# Data Preparation

Preparation is documented in `artifacts/notebooks/02_preprocessing.ipynb`. It records data quality, transformations, and the protocol used by the model published in notebook 03; both share `src/regime_anomaly/preprocessing.py`.

!!! warning "Proposed decisions"
    The choices below are evidence-based proposals pending team approval. Notebook 03
    compares candidates and selects electrical variables for the primary regime feature
    set; the K-Means validation silhouette is 0.823.

## Pipeline

1. **Timestamp repair.** Readings are stamped at the end of their 15-minute interval.
   The reading that closes each day (24:00) is stored after 23:45 with the same calendar
   date and `NSM = 0`, so a naive parse places it 24 hours early (365 backward jumps).
   These rows move to the following midnight; the series becomes a continuous
   15-minute grid from 2018-01-01 00:15 to 2019-01-01 00:00.
2. **Structural validation.** Execution stops on nulls, duplicated timestamps, frequency
   gaps, negative energy, power factor outside 0–100, or unknown calendar categories.
3. **Calendar features (row-local).** Sine/cosine of time of day (from `NSM`) and day of
   week, plus a weekend flag.
4. **Chronological split.** Train January–August (23,328 rows), validation
   September–October (5,856), test November–December (5,856). A reading stamped exactly
   on a boundary closes the earlier period and stays on that side. The test period is
   frozen until final evaluation.
5. **Transformations, fitted on train only.** `log1p` on energy variables,
   `log1p(100 − PF)` on power factors, then `StandardScaler`.

## Feature sets

| Set | Inputs | Purpose |
| --- | --- | --- |
| `regime` | 3 energy + 2 power-factor variables | main regime clustering |
| `regime_with_calendar` | `regime` + 5 calendar features | sensitivity analysis |
| `anomaly` | `regime` + time of day + weekend flag | contextual anomaly detection |

## Key evidence

- **`Load_Type` is strongly associated with the calendar.** From 00:00 to 08:59 it is
  always `Light_Load` in the training data. A majority rule using the 15-minute slot,
  week status, and month reproduces 92.3% of training labels **on the same data used to
  construct the rule**; using hour instead of the 15-minute slot gives 87.2%. This is
  compatible with a time-of-use schedule, but does not establish how labels were assigned.
  The main regime set excludes calendar inputs so the clusters describe electrical profiles.
- **CO2 is excluded** from all feature sets: Pearson ≈ 0.99 with usage, only eight
  distinct values, 58% zeros. It stays available for profiling.
- **Extremes are kept.** Finding unusual observations is a project goal; clipping would
  erase that signal.
- **Drift exists.** Median usage is about 23% lower in validation than in training, so
  validation also measures temporal robustness.

The figure below comes from notebook 02's transformation cell. It shows distributions
before and after transformation; model and feature-set comparison is in [Modeling](modeling.md).

![Distributions before and after transformation in notebook 02](assets/images/notebook-02-transformations.png)

*Figure — Electrical feature transformations, stored output from notebook 02.*

## Leakage boundary

`Load_Type` is never a feature (`assert_no_label` guards every feature set). Notebook 02
examines its calendar relationship on training data; notebook 01 also reports its
full-year descriptive frequency, and notebook 03 uses labels for external evaluation
and a separate supervised experiment. Fitted transformers are not serialized during
preparation; notebook 03 refits them on train and stores them with the final model.

## Preparation outputs

- `artifacts/data/processed/prepared_dataset.csv`
- `artifacts/metadata/preprocessing.json` (raw-file SHA-256, boundaries, feature sets,
  quality report, library versions)
- `artifacts/tables/preprocessamento_*.csv` and figures `21`–`24` in `artifacts/images/`

The first two files are part of the tracked dashboard snapshot. Tables and figures
are regenerated locally and ignored by Git.

## Decisions still open

- leading kVarh and leading power factor keep a large mass at their limit (0 / 100%);
  test a binary "at limit" indicator;
- redundancy of the leading kVarh × leading power-factor pair (Spearman ≈ −0.97);
- whether a different operational alert-rate assumption should replace the 1% threshold
  calibrated on validation.

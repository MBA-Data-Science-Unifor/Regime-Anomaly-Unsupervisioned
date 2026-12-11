# Evaluation

The base model was evaluated on November–December after the model, preprocessing and
anomaly threshold were fixed. Earlier exploratory analysis covered the full year, so
this is not a fully independent test. The main values come from
`artifacts/metadata/final_metrics.json` and the outputs of notebook 03.

## Internal evidence on test

| Metric | Validation | Test |
| --- | --- | --- |
| Silhouette | 0.823 | 0.768 |
| Davies–Bouldin | 0.261 | 0.332 |
| Smallest group share | 21.3% | 24.3% |
| Raw alert rate (assumed 1%) | 1.01% | 0.84% |

Regime shares stay close across periods: idle inductive 38% / 42% / 41%, idle
capacitive 24% / 21% / 24%, production 38% / 37% / 34% (train / validation / test).

Mean silhouette by regime on validation / test was 0.921 / 0.813 (idle inductive),
0.889 / 0.843 (idle capacitive), and 0.670 / 0.662 (production), on samples of
5,000 readings per split. Production has the lowest mean silhouette in this diagnostic.
These internal measures do not establish operational truth.


## Anomaly evidence

- the Isolation Forest threshold is 0.6247: the 99th percentile of validation scores;
- the top 1% on validation overlaps 87.4% on average between the reference model and
  models fitted with four other seeds (Jaccard), which supports reproducibility of
  the highest-ranked signals;
- 40.7% of validation alerts recur at the same weekday and time in three or more
  weeks, so recurrence is operational context rather than proof of a fault.
- the 1% rate is an operating assumption: there are no fault labels to estimate it.

Notebook 03 reports score medians, 95th and 99th percentiles, and raw alert rates for
each split. The 99th percentiles are 0.635 on train, 0.625 on validation, and 0.620
on test; raw alert rates are 2.02%, 1.01%, and 0.84%, respectively. Differences may
reflect seasonal variation and do not measure fault detection accuracy. Train scores
are descriptive because the detector was fitted on the same readings. Source:
`modelagem_diagnostico_escores_anomalia.csv`.

## External agreement with Load_Type

Notebook 03 compares all fitted K-Means and GMM candidates with `Load_Type` using
ARI and NMI, as well as accuracy, balanced accuracy and macro F1 after mapping each
cluster to its most frequent training label. Multiple clusters can map to the same
class. This post-hoc comparison does not train or select the clustering models.
Calendar features change the question and may improve label agreement without
improving electrical regime discovery. The historical test is not independent.

Notebook `03_Modeling.ipynb` includes a separate supervised KNN experiment. The
configuration selected on validation uses calendar features and 15 neighbors: macro F1
is 0.919 on validation and 0.593 on the historical test. Test accuracy is 69.9%,
versus 53.1% for the training-majority baseline. Recall is 93.6% for Light_Load,
36.4% for Maximum_Load, and 47.9% for Medium_Load. The decline between periods
requires investigation; prior full-year exploration limits test independence. This
classifies an already measured interval and does not validate anomaly detection.
Mapping each cluster to its most frequent training label gives test accuracy 59.6%,
balanced accuracy 55.9%, and macro F1 54.0%, versus 53.1% for the majority training
class. One-vs-rest AUC is 0.881 for Light_Load, 0.708 for Maximum_Load, and 0.749
for Medium_Load. Scores are training class proportions within each cluster, not
calibrated probabilities. These results concern Load_Type, not fault detection; no
fault labels are available for anomaly precision or ROC.

| Reference on test | ARI | NMI |
| --- | --- | --- |
| selected model (`regime` / K-Means) | 0.342 | 0.304 |
| sensitivity (`regime_with_calendar` / K-Means) | 0.355 | 0.315 |
| calendar majority rule (hour × week status, uses train labels) | 0.494 | 0.342 |

Agreement with `Load_Type` is below that of the calendar rule. This is consistent
with notebook 02's finding that `Load_Type` is strongly associated with weekday and
hour, while the selected clusters were fitted to electrical measurements. The source
of the labels is not confirmed by this comparison. The production cluster contains
both `Medium_Load` and `Maximum_Load` readings, and about 92% of the idle-inductive
cluster is `Light_Load` on test. These associations do not validate the regime names.

!!! note "Protocol deviation"
    The protocol specified the calendar reference with hour, week status **and month**.
    November and December are absent from training, so that rule collapses to a
    constant (ARI = 0). The reference uses hour and week status. This affects only the
    reference, not model selection, which was already frozen.

The notebooks do not present fault labels or a post-hoc table of anomaly rates by
`Load_Type`. Such a table would not measure fault detection quality.

## Transition filter (model v1.1)

![Alerts before and after transition filtering in notebook 03](assets/images/notebook-03-transition-filter.png)

*Figure — Alert counts before and after filtering, stored output from notebook 03.*

Section 10 of notebook 03 suppresses alerts on regime boundaries, keeping the v1.0
threshold. Its activation rule requires boundary alerts to be at least 3× as common
as expected from the boundary reading share on validation. The observed lift was
9.5×: 88% of validation alerts occurred on boundaries, compared with about 9% of
validation readings. The notebook also inspected test boundary rates while evaluating
this change, so the test is descriptive rather than an independent confirmation of
the filter.

| Split | Alerts v1.0 | Alerts v1.1 | Rate v1.1 |
| --- | --- | --- | --- |
| validation | 59 | 7 | 0.12% |
| test | 49 | 5 | 0.09% |

As a sensitivity check, recalibrating the threshold to the 99th percentile of
non-boundary validation readings would lower it to 0.5956 and produce 54 validation
alerts, compared with 7 when keeping the v1.0 threshold and applying the filter.

The filter can suppress a relevant event that coincides with a regime change. In
continuous operation, confirming whether a reading lies on a boundary can require
the following reading, up to 15 minutes later. `is_anomaly_raw` and `anomaly_score`
remain published so suppressed alerts can still be reviewed.

## Guardrails respected

- `Load_Type` was excluded from fitting the unsupervised regime and anomaly models.
  Its cardinality informed the three-group hypothesis, and its train-only inspection
  in notebook 02 informed the choice to exclude calendar features from the primary
  regime set. After unsupervised model selection, train labels were also used to map
  clusters to classes for the external comparison. The separate supervised KNN
  experiment uses `Load_Type` as its training label;
- the anomaly threshold was chosen on validation and reported on test;
- PCA/t-SNE were not used for selection; internal clustering metrics were calculated
  in the transformed feature space.

## Limitations

- one year of data, so seasonality cannot be validated across cycles;
- regime names come from profile interpretation and need validation with plant staff;
- no fault labels: anomaly precision cannot be measured.

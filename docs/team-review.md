# Team Review

The notebooks document model selection and historical evaluation. The regime names and
the value of the alerts still need review by people familiar with the plant. Each
reading covers the 15 minutes ending at its corrected timestamp (notebook 02).

## 1. Decisions for project team review

| # | Decision used in notebooks 02–03 | Evidence presented there | Question for review |
| --- | --- | --- | --- |
| D1 | Move each day-closing `00:00` reading to the next midnight | Notebook 02 shows 365 backward jumps under a naive parse and a continuous 15-minute series after correction. | Confirm the source's end-of-interval convention. |
| D2 | Split chronologically: Jan–Aug / Sep–Oct / Nov–Dec | Notebook 02 reports 23,328 / 5,856 / 5,856 readings. | Is this historical split appropriate for the intended use? |
| D3 | Exclude calendar variables from the main regime features | An in-sample calendar majority rule matches 92.3% of training `Load_Type` labels; notebook 03 compares the electrical and calendar feature sets separately. | Should the main groups describe electrical measurements? |
| D4 | Exclude CO₂ from model features | Training Pearson correlation with consumption is 0.986; CO₂ has eight distinct values. | Keep it available for describing groups? |
| D5 | Transform energy with `log1p` and power factor with `log1p(100 − PF)` | Notebook 02 reports consumption skewness changing from 1.142 to 0.429. | Are these transformations suitable for later data? |
| D6 | Retain extreme readings | Detecting unusual readings is a project objective; notebook 02 does not remove them. | Are there known measurement errors that need separate handling? |
| D7 | Select among eligible three-group models by validation silhouette | Notebook 03 applies bootstrap ARI ≥ 0.80 and smallest-group share ≥ 5%; electrical K-Means has silhouette 0.823 and bootstrap ARI 0.999. | Do these internal criteria serve the intended analysis? |
| D8 | Set the raw alert threshold at the validation score's 99th percentile | Notebook 03 reports 59 raw alerts in validation and 49 in the historical test. | What review volume can the operation support? |
| D9 | Use hour and week status for the calendar reference | Notebook 03 omits month from that reference because November and December are absent from training; it reports test ARI 0.494 for the reference. | Is this deviation from the proposed reference acceptable? |

These decisions describe the published analysis; the notebooks do not record formal
plant approval.

## 2. Regime names for plant review

Notebook 03 assigns names from the **training electrical profiles**. Its reported
medians are:

| Proposed name | Consumption | Electrical profile |
| --- | ---: | --- |
| Idle, inductive | 3.20 kWh | 4.61 kVarh lagging reactive energy; 59.75% lagging power factor |
| Idle, capacitive | 3.92 kWh | 16.96 kVarh leading reactive energy; 21.58% leading power factor |
| Production | 60.66 kWh | 28.69 kVarh lagging reactive energy; 91.84% lagging power factor |

The labels describe measured profiles. The notebooks do not identify equipment states
or establish what causes the leading reactive energy.

**Questions for plant staff**

1. Do the three names match the plant's actual operating states?
2. Does the leading reactive energy relate to compensation equipment or another process?
3. Do the daily and weekly patterns shown in notebooks 01 and 03 match the operating schedule?
4. Which terms should appear in operational reports?

## 3. Alert triage for operations

Notebook 03 calibrates an Isolation Forest threshold of 0.6247 on validation. Its
transition filter marks a boundary when a reading's predicted regime differs from a
neighbor's. The reported counts are:

| Period | Raw alerts | Alerts after boundary filter | Raw alerts on boundaries |
| --- | ---: | ---: | ---: |
| Validation | 59 | 7 | 52 |
| Historical test | 49 | 5 | 44 |

The validation boundary concentration is 9.5 times the share of boundary readings,
which triggered the filter rule in notebook 03. This shows an association with
predicted regime changes; it does not establish that those changes are routine or that
filtering is safe. The notebook also reports that 40.7% of raw validation alerts share
a weekday and time with alerts in at least three different weeks. Recurrence alone
does not identify a cause.

**Proposed review:** inspect alerts retained and suppressed by the filter, record
whether each is a routine event, a relevant incident, or uncertain, and review a sample
of readings without alerts. Plant feedback is needed before estimating fault-detection
quality or choosing an operational alert rate. The published `is_anomaly_raw` and
`anomaly_score` fields preserve the unfiltered signals for that review.

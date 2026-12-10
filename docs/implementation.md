# Implementation

The Streamlit application presents historical results, not live sensor data. Its
sidebar offers **Project presentation**, **Overview**, **Scenarios**, and **Artifacts**
(the interface labels are in Portuguese). Overview includes findings, models, energy
and regimes, and readings and alerts. Direct CSV inference with the published
unsupervised bundle is in the models section. The separate supervised KNN is also
used by the replay when its artifact is available. The dashboard does not refit models.

## Scenario laboratory

The laboratory compares a reference series with proportionally modified readings and
replays the published regime and anomaly models. Three sources are available:

| Source | How it works | What it can show |
| --- | --- | --- |
| Synthetic series (NumPy) | Samples 2018 electrical profiles by time of day and adds small random variation; selected dates set the calendar, and a seed makes sampling reproducible. | Sensitivity to artificial inputs and calendar. Dates in another year do not make these actual readings from that year. |
| Historical CSV | Validates a UCI-layout or compatible snake_case file with consecutive 15-minute readings and applies the frozen models. | Behavior on supplied readings; fault accuracy still requires independent fault labels. |
| Historical validation (2018) | Uses the project's September–October validation readings. | Comparison with known readings already used during development; modified readings are hypothetical. |

Users select a period and percentage changes for consumption, leading reactive energy,
and lagging power factor. Each change applies to every selected reading. For example,
10 kWh with `+20%` becomes 12 kWh, while a power factor of 80% with `-20%` becomes
64%; the factor is clipped to 0–100 and energy cannot fall below zero. Multiplying a
zero reactive-energy value leaves it at zero. Consumption defaults to `+20%`: use
`0%` in all three fields for an unchanged replay. Animation resolution changes the
displayed frames, not per-reading calculations.

The result cards show simulated readings, raw alerts, alerts retained after transition
filtering, and the largest absolute change in anomaly score. A high score means a
reading is unusual for the model; it is not a probability of failure. The filter can
also suppress relevant events. The synchronized plots compare consumption and scores,
show regimes in a two-variable projection, and summarize counts up to the animation
position. The cards above describe the complete period. Original `Load_Type` labels,
when provided, are not recalculated after simulated changes. A CSV download contains
the per-reading results.

Named single-reading tests such as “high consumption” and “intense combined stress”
were recorded in the retrospective review and are not separate options in the current interface.
See [Evaluation](evaluation.md) for their recorded results and limitations.

## Components

| Component | Responsibility |
| --- | --- |
| artifacts/notebooks | investigation and experiment records |
| src/regime_anomaly | approved reusable code |
| artifacts | local generated publication contract |
| src/app.py | historical dashboard, inference and simulations without model refitting |
| docs | methodology, evidence, decisions, and limitations |
| tests | preprocessing, model bundle, manifest, and translation checks |

## Artifact policy

Some data and artifacts are versioned and others are generated locally or ignored by
Git; check the repository and `.gitignore` for each file. `metadata/manifest.json`
records the raw file's size, SHA-256 hash, UCI identifier, DOI
and license, the SHA-256 hash of every published artifact, and the reproduction steps.

Streamlit must not train or rewrite analytical artifacts. It remains usable in an
informational mode when optional artifacts are absent and reads results published to
`data/processed/analysis_results.csv`.

The dashboard presents historical results as a monitoring simulation; alerts support
operational investigation and are not fault diagnoses or maintenance predictions.

## Execution

To present the dashboard after cloning, with Python 3.12+ and `uv`:

    uv sync --locked --no-dev
    uv run --no-dev streamlit run src/app.py

The raw CSV, results, manifest, and required models are already tracked in Git.
To read the documentation locally, run in another terminal:

    uv sync --locked --no-dev --group docs
    uv run --no-dev --group docs invoke docs

Open the address shown by MkDocs (by default, `http://127.0.0.1:8000/`).
To reproduce the analysis or work on documentation and tests, optionally run:

    uv sync --locked --group analysis --group docs --group test
    uv run invoke notebooks                 # 01 to 03 in order; --start 03_Modeling to resume
    uv run regime-analysis                  # compare artifacts with the manifest
    uv run invoke docs --build --strict
    uv run pytest

`regime-analysis` exits with status 1 when a registered artifact is missing or its hash
differs, so it can guard a deployment step.

## Not yet defined

Monitoring and retraining depend on the pending team review (see
[Status](status.md)): the alert rate and regime names must be confirmed before drift
thresholds or a retraining schedule make sense.

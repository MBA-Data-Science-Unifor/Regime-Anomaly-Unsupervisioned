"""Controlled, non-publishing sensitivity scenarios for the anomaly detector."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import preprocessing as pp

SCENARIO_VARIABLES = (pp.USAGE, pp.LEADING_KVARH, pp.LAGGING_PF)


def prepare_generalization_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate an external historical CSV for frozen-model generalization replay.

    The model is never fitted again.  Unlike the project's 2018 prepared dataset,
    this frame is deliberately not assigned to train/validation/test: it represents
    an out-of-sample period supplied by the user.
    """
    prepared = pp.parse_timestamps(frame)
    pp.validate_frame(prepared)
    prepared[pp.SPLIT_COLUMN] = "generalization"
    return pp.add_calendar_features(prepared)


def generate_synthetic_generalization_frame(
    reference: pd.DataFrame, *, start, end, seed: int = 42
) -> pd.DataFrame:
    """Generate a reproducible 15-minute series for an arbitrary date interval.

    Electrical readings are sampled by time of day from the supplied historical
    reference, with small Gaussian noise. This preserves plausible operating shapes
    while making it clear that the result is a sensitivity simulation, not evidence
    of real-world generalization.
    """
    start_at = pd.Timestamp(start).normalize()
    end_at = pd.Timestamp(end).normalize() + pd.Timedelta(days=1)
    if end_at <= start_at:
        raise ValueError("A data final deve ser posterior à data inicial.")
    timestamps = pd.date_range(
        start_at + pp.EXPECTED_FREQUENCY, end_at, freq=pp.EXPECTED_FREQUENCY
    )
    if timestamps.empty:
        raise ValueError("O intervalo sintético não contém leituras.")
    source = reference.copy()
    source[pp.TIMESTAMP_COLUMN] = pd.to_datetime(source[pp.TIMESTAMP_COLUMN])
    source[pp.NSM] = source[pp.TIMESTAMP_COLUMN].dt.hour * 3600 + source[
        pp.TIMESTAMP_COLUMN
    ].dt.minute * 60
    numeric = [*pp.ELECTRICAL_COLUMNS]
    rng = np.random.default_rng(seed)
    pools = {nsm: group[numeric].to_numpy() for nsm, group in source.groupby(pp.NSM)}
    fallback = source[numeric].to_numpy()
    choices = []
    for timestamp in timestamps:
        time_of_day = timestamp.hour * 3600 + timestamp.minute * 60
        pool = pools.get(time_of_day, fallback)
        choices.append(pool[rng.integers(len(pool))])
    generated = pd.DataFrame(np.vstack(choices), columns=numeric)
    generated[pp.USAGE] = np.maximum(
        0, generated[pp.USAGE] * (1 + rng.normal(0, 0.03, len(generated)))
    )
    generated[pp.LEADING_KVARH] = np.maximum(
        0, generated[pp.LEADING_KVARH] * (1 + rng.normal(0, 0.03, len(generated)))
    )
    generated[pp.LAGGING_KVARH] = np.maximum(0, generated[pp.LAGGING_KVARH])
    generated[pp.LAGGING_PF] = np.clip(generated[pp.LAGGING_PF], 0, 100)
    generated[pp.LEADING_PF] = np.clip(generated[pp.LEADING_PF], 0, 100)
    generated[pp.TIMESTAMP_COLUMN] = timestamps
    generated[pp.NSM] = timestamps.hour * 3600 + timestamps.minute * 60
    generated[pp.DAY_OF_WEEK] = timestamps.day_name()
    generated[pp.WEEK_STATUS] = np.where(timestamps.day_of_week >= 5, "Weekend", "Weekday")
    generated[pp.SPLIT_COLUMN] = "synthetic"
    return pp.add_calendar_features(generated)


def anomaly_scenarios(bundle, prepared: pd.DataFrame, *, day=None, custom=None) -> pd.DataFrame:
    """Perturb one validation reading in its original day and keep neighbors intact.

    These artificial inputs are sensitivity probes, not verified fault examples.
    The raw and filtered decisions are both returned because the transition filter
    uses adjacent readings. Neither the supplied frame nor the model is modified.
    """
    validation = prepared.loc[prepared[pp.SPLIT_COLUMN] == "validation"].copy()
    if validation.empty:
        raise ValueError("Não há leituras de validação para criar cenários.")
    validation[pp.TIMESTAMP_COLUMN] = pd.to_datetime(validation[pp.TIMESTAMP_COLUMN])
    validation = validation.sort_values(pp.TIMESTAMP_COLUMN).reset_index(drop=True)
    interval_days = (validation[pp.TIMESTAMP_COLUMN] - pp.EXPECTED_FREQUENCY).dt.normalize()
    first_day = pd.Timestamp(day).normalize() if day is not None else interval_days.iloc[0]
    day = validation.loc[interval_days == first_day].reset_index(drop=True)
    if len(day) < 3 or not day[pp.TIMESTAMP_COLUMN].diff().dropna().eq(pp.EXPECTED_FREQUENCY).all():
        raise ValueError("São necessárias pelo menos três leituras consecutivas no dia.")
    original = bundle.predict(day)
    candidates = original.loc[~original["regime_boundary"] & ~original["is_anomaly_raw"]].copy()
    candidates = candidates.loc[(candidates.index > 0) & (candidates.index < len(day) - 1)]
    if candidates.empty:
        raise ValueError("Não há leitura de referência sem alerta e fora de fronteira nesse dia.")
    idx = (candidates["anomaly_score"] - candidates["anomaly_score"].median()).abs().idxmin()
    baseline = day.loc[idx]
    changes = [
        ("Referência histórica", {}),
        ("Consumo elevado", {pp.USAGE: max(float(baseline[pp.USAGE]) * 3, 150.0)}),
        ("Reativa adiantada elevada", {pp.LEADING_KVARH: 50.0}),
        ("Fator de potência atrasado baixo", {pp.LAGGING_PF: 5.0}),
        (
            "Consumo e reativa elevados",
            {pp.USAGE: max(float(baseline[pp.USAGE]) * 3, 150.0), pp.LEADING_KVARH: 50.0},
        ),
        (
            "Estresse combinado intenso",
            {pp.USAGE: 500.0, pp.LEADING_KVARH: 100.0, pp.LAGGING_PF: 1.0},
        ),
    ]
    if custom is not None:
        permitted = {pp.USAGE, pp.LEADING_KVARH, pp.LAGGING_PF}
        if set(custom) - permitted:
            raise ValueError("O cenário personalizado contém variáveis não suportadas.")
        for column, value in custom.items():
            if pd.isna(value) or value < 0 or (column == pp.LAGGING_PF and value > 100):
                raise ValueError(
                    "Valores de cenário inválidos: energia deve ser não negativa e FP entre 0 e 100."
                )
        changes.append(("Cenário personalizado", custom))
    records = []
    reference_score = float(original.loc[idx, "anomaly_score"])
    for name, modifications in changes:
        scenario = day.copy(deep=True)
        for column, value in modifications.items():
            scenario.loc[idx, column] = value
        result = bundle.predict(scenario).loc[idx]
        records.append(
            {
                "cenario": name,
                "timestamp": scenario.loc[idx, pp.TIMESTAMP_COLUMN],
                "consumo_kwh": scenario.loc[idx, pp.USAGE],
                "reativa_adiantada_kvarh": scenario.loc[idx, pp.LEADING_KVARH],
                "fp_atrasado_pct": scenario.loc[idx, pp.LAGGING_PF],
                "regime": result["regime_name"],
                "escore": result["anomaly_score"],
                "diferenca_escore": result["anomaly_score"] - reference_score,
                "alerta_bruto": bool(result["is_anomaly_raw"]),
                "fronteira": bool(result["regime_boundary"]),
                "alerta_filtrado": bool(result["is_anomaly"]),
            }
        )
    return pd.DataFrame(records)


def timeline_scenario(
    bundle,
    prepared: pd.DataFrame,
    *,
    start,
    end,
    variations: dict[str, float],
    validation_only: bool = True,
    supervised_model=None,
) -> pd.DataFrame:
    """Replay a validation interval after proportional changes to selected inputs.

    ``variations`` maps a supported input to a percentage change (for example,
    ``{usage_kwh: 20}``).  The historical series is retained as the baseline and
    the published bundle is applied to the complete modified interval, so regime
    transitions and the detector's temporal filter are evaluated together.
    """
    unsupported = set(variations) - set(SCENARIO_VARIABLES)
    if unsupported:
        raise ValueError(f"Variáveis de cenário não suportadas: {sorted(unsupported)}")
    if any(pd.isna(value) for value in variations.values()):
        raise ValueError("As variações do cenário precisam ser numéricas.")

    source = prepared.copy()
    if validation_only:
        source = source.loc[source[pp.SPLIT_COLUMN] == "validation"].copy()
    if source.empty:
        label = "validação" if validation_only else "período externo"
        raise ValueError(f"Não há leituras no conjunto de {label} para criar cenários.")
    source[pp.TIMESTAMP_COLUMN] = pd.to_datetime(source[pp.TIMESTAMP_COLUMN])
    source = source.sort_values(pp.TIMESTAMP_COLUMN).reset_index(drop=True)
    start_at = pd.Timestamp(start).normalize()
    end_at = pd.Timestamp(end).normalize() + pd.Timedelta(days=1)
    if end_at <= start_at:
        raise ValueError("A data final deve ser posterior à data inicial.")
    selected = source[pp.TIMESTAMP_COLUMN].between(start_at, end_at, inclusive="left")
    if not selected.any():
        raise ValueError("O intervalo escolhido não contém leituras de validação.")

    # Retain one neighbouring reading on each side. This makes boundary detection at
    # interval edges consistent with a replay of the same historical sequence.
    positions = selected.to_numpy().nonzero()[0]
    replay_start = max(0, positions[0] - 1)
    replay_end = min(len(source), positions[-1] + 2)
    baseline = source.iloc[replay_start:replay_end].copy()
    simulated = baseline.copy(deep=True)
    for column, percentage in variations.items():
        simulated[column] = simulated[column] * (1 + float(percentage) / 100)
    for column in (pp.USAGE, pp.LEADING_KVARH):
        simulated[column] = simulated[column].clip(lower=0)
    simulated[pp.LAGGING_PF] = simulated[pp.LAGGING_PF].clip(lower=0, upper=100)

    original = bundle.predict(baseline).reset_index(drop=True)
    predicted = bundle.predict(simulated).reset_index(drop=True)
    output = pd.DataFrame(
        {
            "timestamp": predicted[pp.TIMESTAMP_COLUMN],
            "consumo_base_kwh": baseline[pp.USAGE].to_numpy(),
            "consumo_simulado_kwh": simulated[pp.USAGE].to_numpy(),
            "reativa_adiantada_base_kvarh": baseline[pp.LEADING_KVARH].to_numpy(),
            "reativa_adiantada_simulada_kvarh": simulated[pp.LEADING_KVARH].to_numpy(),
            "fp_atrasado_base_pct": baseline[pp.LAGGING_PF].to_numpy(),
            "fp_atrasado_simulado_pct": simulated[pp.LAGGING_PF].to_numpy(),
            "regime_base": original["regime_name"],
            "regime_simulado": predicted["regime_name"],
            "escore_base": original["anomaly_score"],
            "escore_simulado": predicted["anomaly_score"],
            "alerta_bruto": predicted["is_anomaly_raw"].astype(bool),
            "fronteira_regime": predicted["regime_boundary"].astype(bool),
            "alerta_filtrado": predicted["is_anomaly"].astype(bool),
        }
    )
    output["diferenca_escore"] = output["escore_simulado"] - output["escore_base"]
    if pp.LABEL in baseline.columns:
        output["tipo_carga_referencia"] = baseline[pp.LABEL].to_numpy()
    if supervised_model is not None:
        features = bundle._features(pp.normalize_columns(simulated))
        output["tipo_carga_previsto"] = supervised_model.predict(features)
    return output.loc[selected.iloc[replay_start:replay_end].to_numpy()].reset_index(drop=True)

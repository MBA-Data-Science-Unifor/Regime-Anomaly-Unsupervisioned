import numpy as np
import pandas as pd
import pytest

from regime_anomaly import preprocessing as pp
from regime_anomaly.scenarios import (
    anomaly_scenarios,
    generate_synthetic_generalization_frame,
    prepare_generalization_frame,
    timeline_scenario,
)


class FakeBundle:
    def predict(self, frame):
        result = frame.copy()
        result["anomaly_score"] = result[pp.USAGE] / 100
        result["is_anomaly_raw"] = result["anomaly_score"] >= 1
        result["regime_boundary"] = result["is_anomaly_raw"]
        result["is_anomaly"] = result["is_anomaly_raw"] & ~result["regime_boundary"]
        result["regime_name"] = "perfil"
        return result


def test_scenarios_keep_input_and_show_raw_and_filtered_decisions() -> None:
    frame = pd.DataFrame(
        {
            pp.TIMESTAMP_COLUMN: pd.date_range("2018-09-01 00:15", periods=96, freq="15min"),
            pp.SPLIT_COLUMN: "validation",
            pp.USAGE: np.full(96, 10.0),
            pp.LEADING_KVARH: np.full(96, 2.0),
            pp.LAGGING_PF: np.full(96, 90.0),
        }
    )
    before = frame.copy(deep=True)
    result = anomaly_scenarios(FakeBundle(), frame).set_index("cenario")
    pd.testing.assert_frame_equal(frame, before)
    assert not result.loc["Referência histórica", "alerta_bruto"]
    assert result.loc["Consumo elevado", "alerta_bruto"]
    assert result.loc["Consumo elevado", "fronteira"]
    assert not result.loc["Consumo elevado", "alerta_filtrado"]
    assert result["timestamp"].nunique() == 1


def test_scenarios_require_validation_readings() -> None:
    with pytest.raises(ValueError, match="validação"):
        anomaly_scenarios(FakeBundle(), pd.DataFrame({pp.SPLIT_COLUMN: ["train"]}))


def test_scenarios_support_custom_inputs_and_reject_invalid_values() -> None:
    frame = pd.DataFrame(
        {
            pp.TIMESTAMP_COLUMN: pd.date_range("2018-09-01 00:15", periods=96, freq="15min"),
            pp.SPLIT_COLUMN: "validation",
            pp.USAGE: 10.0,
            pp.LEADING_KVARH: 2.0,
            pp.LAGGING_PF: 90.0,
        }
    )
    result = anomaly_scenarios(FakeBundle(), frame, day="2018-09-01", custom={pp.USAGE: 200})
    assert result.set_index("cenario").loc["Cenário personalizado", "consumo_kwh"] == 200
    with pytest.raises(ValueError, match="inválidos"):
        anomaly_scenarios(FakeBundle(), frame, custom={pp.LAGGING_PF: 101})


def test_timeline_scenario_replays_interval_without_changing_source() -> None:
    frame = pd.DataFrame(
        {
            pp.TIMESTAMP_COLUMN: pd.date_range("2018-09-01 00:15", periods=192, freq="15min"),
            pp.SPLIT_COLUMN: "validation",
            pp.USAGE: 10.0,
            pp.LEADING_KVARH: 2.0,
            pp.LAGGING_PF: 90.0,
        }
    )
    before = frame.copy(deep=True)
    result = timeline_scenario(
        FakeBundle(),
        frame,
        start="2018-09-01",
        end="2018-09-01",
        variations={pp.USAGE: 100, pp.LEADING_KVARH: -50, pp.LAGGING_PF: 20},
    )
    pd.testing.assert_frame_equal(frame, before)
    assert len(result) == 95
    assert (result["consumo_simulado_kwh"] == 20).all()
    assert (result["reativa_adiantada_simulada_kvarh"] == 1).all()
    assert (result["fp_atrasado_simulado_pct"] == 100).all()
    assert result["timestamp"].min() == pd.Timestamp("2018-09-01 00:15")


def test_generalization_frame_accepts_another_year_without_assigning_project_split() -> None:
    raw = pd.DataFrame(
        {
            "date": pd.date_range("2020-01-01 00:15", periods=4, freq="15min").strftime(
                "%d/%m/%Y %H:%M"
            ),
            pp.USAGE: 10.0,
            pp.LAGGING_KVARH: 2.0,
            pp.LEADING_KVARH: 2.0,
            pp.CO2: 0.0,
            pp.LAGGING_PF: 90.0,
            pp.LEADING_PF: 90.0,
            pp.NSM: [900, 1800, 2700, 3600],
            pp.WEEK_STATUS: "Weekday",
            pp.DAY_OF_WEEK: "Wednesday",
        }
    )
    prepared = prepare_generalization_frame(raw)
    assert prepared[pp.SPLIT_COLUMN].eq("generalization").all()
    result = timeline_scenario(
        FakeBundle(),
        prepared,
        start="2020-01-01",
        end="2020-01-01",
        variations={},
        validation_only=False,
    )
    assert len(result) == 4


def test_synthetic_generalization_is_reproducible_for_selected_dates() -> None:
    reference = pd.DataFrame(
        {
            pp.TIMESTAMP_COLUMN: pd.date_range("2018-09-01 00:15", periods=96, freq="15min"),
            pp.USAGE: 10.0,
            pp.LAGGING_KVARH: 2.0,
            pp.LEADING_KVARH: 2.0,
            pp.CO2: 0.0,
            pp.LAGGING_PF: 90.0,
            pp.LEADING_PF: 90.0,
        }
    )
    generated = generate_synthetic_generalization_frame(
        reference, start="2021-03-01", end="2021-03-02", seed=7
    )
    repeated = generate_synthetic_generalization_frame(
        reference, start="2021-03-01", end="2021-03-02", seed=7
    )
    pd.testing.assert_frame_equal(generated, repeated)
    assert len(generated) == 192
    assert generated[pp.TIMESTAMP_COLUMN].min() == pd.Timestamp("2021-03-01 00:15")

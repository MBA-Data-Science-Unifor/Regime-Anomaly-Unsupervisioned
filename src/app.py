"""Dashboard histórico: consumo, regimes, anomalias e cenários controlados."""

from __future__ import annotations

from datetime import date, timedelta
from textwrap import dedent

import joblib
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from regime_anomaly import preprocessing as pp
from regime_anomaly.artifacts import ArtifactStore
from regime_anomaly.dashboard import (
    PREPARED_PATH,
    SUPERVISED_MODEL_PATH,
    alert_masks,
    alert_severity,
    artifact_versions,
    audit_artifacts,
    daily_alert_counts,
    load_metrics,
    load_preprocessing_data,
    load_results,
)
from regime_anomaly.scenarios import (
    generate_synthetic_generalization_frame,
    prepare_generalization_frame,
    timeline_scenario,
)

st.set_page_config(page_title="Steel Energy | Monitoramento", page_icon="⚡", layout="wide")

theme = {
    "background": "#18181B",
    "card": "#27272A",
    "text": "#F4F4F5",
    "muted": "#A1A1AA",
    "border": "#52525B",
    "energy": "#C4A35A",
    "alert": "#EF4444",
    "suppressed": "#A1A1AA",
    "reference": "#D4D4D8",
    "regimes": ["#60A5FA", "#34D399", "#C084FC"],
    "table": "#27272A",
}

st.markdown(
    f"""<style>
    .stApp {{background: {theme["background"]}; color: {theme["text"]}; font-family: "Segoe UI", "Inter", sans-serif;}}
    [data-testid="stSidebar"], [data-testid="stHeader"] {{background: {theme["card"]}; color: {theme["text"]};}}
    [data-testid="stSidebar"] {{border-right: 1px solid {theme["border"]};}}
    [data-testid="stAppViewContainer"], [data-testid="stMain"] {{background: {theme["background"]}; color: {theme["text"]};}}
    .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{color: {theme["text"]};}}
    [data-baseweb="select"] > div, [data-baseweb="input"] > div, [data-baseweb="base-input"] {{background: {theme["card"]}; color: {theme["text"]}; border-color: {theme["border"]};}}
    [data-baseweb="select"] svg {{fill: {theme["text"]};}}
    [data-testid="stSidebar"] button, [data-testid="stMain"] button {{color: {theme["text"]}; border-color: {theme["border"]};}}
    [data-testid="stSidebar"] [data-testid="stButton"] button {{
        justify-content: flex-start; width: 100%; border: 1px solid transparent;
        background: transparent; border-radius: 8px; padding: .55rem .75rem; text-align: left;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button > div {{
        width: 100%; justify-content: flex-start; text-align: left;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button p {{text-align: left;}}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: #3f3f46; border-color: #52525b;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] {{
        background: #514326; border-color: #8d713c; color: #f8e8c2;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] p {{color: #f8e8c2;}}
    [data-testid="stSidebar"] details {{border: 0; background: transparent;}}
    [data-testid="stSidebar"] details summary {{border-radius: 8px; padding: .55rem .75rem;}}
    [data-testid="stSidebar"] details summary:hover {{background: #3f3f46;}}
    [data-testid="stSidebar"] details [data-testid="stExpanderDetails"] {{
        border-left: 1px solid #71603c; margin-left: 1.1rem; padding: .25rem 0 .25rem .5rem;
    }}
    .nav-label {{color: #a1a1aa; font-size: .72rem; font-weight: 700;
        letter-spacing: .12em; margin: .4rem 0 .3rem .75rem;}}
    .stApp button[kind="primary"] {{background: #A68437; color: #18181B; border-color: #A68437;}}
    .stApp button[kind="primary"] p {{color: #18181B;}}
    .stApp button[kind="primary"]:hover {{background: #C4A35A; border-color: #C4A35A; color: #18181B;}}
    [data-testid="stMainBlockContainer"] {{padding-top: 2.5rem; max-width: 1500px;}}
    div[data-testid="stMetric"] {{background: {theme["card"]}; border: 1px solid {theme["border"]};
        border-radius: 10px; padding: 18px 20px; min-height: 105px;}}
    div[data-testid="stMetricLabel"] {{color: {theme["muted"]}; font-size: .92rem;}}
    div[data-testid="stMetricValue"] {{color: {theme["text"]}; font-weight: 600;}}
    div[data-testid="stVerticalBlockBorderWrapper"] > div {{background: {theme["card"]};
        border: 1px solid {theme["border"]}; border-radius: 10px;}}
    .stTabs [data-baseweb="tab-list"] {{gap: 8px; border-bottom: 1px solid {theme["border"]};}}
    .stTabs [data-baseweb="tab"] {{padding: 12px 14px; color: {theme["muted"]}; font-size: .95rem; font-weight: 600;}}
    .stTabs [aria-selected="true"] {{color: {theme["energy"]};}}
    .eyebrow {{font-size: .78rem; color: {theme["energy"]}; letter-spacing: .12em; font-weight: 700;}}
    .subtitle {{color: {theme["muted"]}; margin-top: -.45rem; font-size: 1rem;}}
    </style>""",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def cached_audit(versions: tuple[int, ...]) -> pd.DataFrame:
    return audit_artifacts()


@st.cache_data(show_spinner=False)
def cached_results(version: int) -> pd.DataFrame:
    return load_results(version)


@st.cache_data(show_spinner=False)
def cached_metrics(version: int) -> dict:
    return load_metrics()


@st.cache_data(show_spinner=False)
def cached_preprocessing(version: int) -> dict:
    return load_preprocessing_data()


@st.cache_data(show_spinner=False)
def cached_prepared(version: int) -> pd.DataFrame:
    frame = pd.read_csv(PREPARED_PATH, parse_dates=[pp.TIMESTAMP_COLUMN])
    return frame


@st.cache_data(show_spinner=False, max_entries=4)
def cached_load_predictions(
    timestamps: tuple[pd.Timestamp, ...],
    prepared_version: int,
    model_version: int,
    supervised_version: int,
) -> pd.Series:
    prepared = cached_prepared(prepared_version)
    selected = prepared.loc[prepared[pp.TIMESTAMP_COLUMN].isin(timestamps)]
    if selected.empty:
        return pd.Series(dtype="object")
    bundle = ArtifactStore().model()
    classifier = joblib.load(SUPERVISED_MODEL_PATH)
    features = bundle._features(pp.normalize_columns(selected))
    return pd.Series(classifier.predict(features), name="Tipo de carga")


def usable(audit: pd.DataFrame, *names: str) -> bool:
    statuses = audit.set_index("Artefato")["Integridade"]
    return all(statuses.get(name) in ("Íntegro", "Não verificado") for name in names)


def status_warning(audit: pd.DataFrame, *names: str) -> None:
    relevant = audit[audit["Artefato"].isin(names)]
    unavailable = relevant[
        relevant["Integridade"].isin(
            ["Ausente", "Divergente", "Indisponível", "Proveniência divergente"]
        )
    ]
    if not unavailable.empty:
        st.warning(
            "Artefatos indisponíveis ou divergentes: "
            + ", ".join(unavailable["Artefato"])
            + ". Consulte a aba Artefatos."
        )
    elif (relevant["Integridade"] == "Não verificado").any():
        st.warning(
            "Integridade não verificada: o manifesto não contém todos os artefatos desta seção."
        )


def plot_style(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Segoe UI, Inter, sans-serif", "size": 15, "color": theme["text"]},
        hoverlabel={
            "bgcolor": theme["card"],
            "bordercolor": theme["border"],
            "font": {"size": 14, "color": theme["text"]},
        },
        legend={"font": {"size": 14, "color": theme["text"]}, "bgcolor": "rgba(0,0,0,0)"},
        margin={"l": 65, "r": 25, "t": 35, "b": 65},
        legend_title_text="",
        colorway=[theme["energy"], *theme["regimes"], theme["alert"]],
    )
    axis_style = {
        "gridcolor": theme["border"],
        "linecolor": theme["border"],
        "tickfont": {"size": 14, "color": theme["text"]},
        "title_font": {"size": 15, "color": theme["text"]},
        "zerolinecolor": theme["border"],
    }
    fig.update_xaxes(**axis_style)
    fig.update_yaxes(**axis_style)
    # Plotly renders the trace name in a separate secondary hover label.
    # Give both labels the same dark background and light text for contrast.
    fig.update_traces(
        hoverlabel={
            "bgcolor": theme["card"],
            "bordercolor": theme["border"],
            "font": {"size": 14, "color": theme["text"]},
        },
        selector=lambda trace: trace.type != "table",
    )
    return fig


def themed_dataframe(frame: pd.DataFrame, **kwargs) -> None:
    """Apply the dashboard palette to dataframe cells while retaining table interaction."""
    styled = frame.style.set_properties(
        **{"background-color": str(theme["table"]), "color": str(theme["text"])}  # type: ignore[arg-type]
    )
    st.dataframe(styled, **kwargs)


@st.cache_data(show_spinner=False, max_entries=2)
def replay_figure(output: pd.DataFrame, threshold: float, max_frames: int) -> go.Figure:
    """Build one synchronized animation for all replay views."""
    positions = list(range(0, len(output), max(1, -(-len(output) // max_frames))))
    if positions[-1] != len(output) - 1:
        positions.append(len(output) - 1)
    regimes = sorted(output["regime_simulado"].dropna().unique())
    colors = theme["regimes"]
    has_load = "tipo_carga_referencia" in output and output["tipo_carga_referencia"].notna().any()
    group_columns = (
        (["tipo_carga_referencia"] if has_load else [])
        + (["tipo_carga_previsto"] if "tipo_carga_previsto" in output else [])
        + ["regime_simulado"]
    )
    table_rows = len(output.groupby(group_columns, dropna=False))
    table_height = max(180, 55 + 28 * table_rows)
    chart_height = 850
    figure_height = chart_height + table_height + 180
    fig = make_subplots(
        rows=3,
        cols=2,
        specs=[[{"colspan": 2}, None], [{}, {}], [{"colspan": 2, "type": "table"}, None]],
        subplot_titles=(
            "Consumo ao longo do tempo",
            "Escore de anomalia",
            "Regimes previstos",
            "Resumo por regime",
        ),
        vertical_spacing=0.06,
        row_heights=[425, 425, table_height],
    )
    fig.add_trace(
        go.Scatter(name="Referência", line={"color": theme["reference"], "width": 1}), row=1, col=1
    )
    fig.add_trace(
        go.Scatter(name="Simulado", line={"color": theme["energy"], "width": 2}), row=1, col=1
    )
    fig.add_trace(
        go.Scatter(
            name="Anomalia filtrada",
            mode="markers",
            marker={"color": theme["alert"], "size": 9, "symbol": "x"},
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(name="Escore de referência", line={"color": theme["reference"]}), row=2, col=1
    )
    fig.add_trace(go.Scatter(name="Escore simulado", line={"color": theme["energy"]}), row=2, col=1)
    for index, regime in enumerate(regimes):
        fig.add_trace(
            go.Scatter(
                name=str(regime),
                mode="markers",
                marker={"color": colors[index % len(colors)], "size": 6, "opacity": 0.7},
                hovertemplate="Regime: %{fullData.name}<br>Consumo: %{x:.2f} kWh<br>Reativa adiantada: %{y:.2f} kvarh<br>Data: %{text}<extra></extra>",
            ),
            row=2,
            col=2,
        )
    fig.add_trace(
        go.Scatter(
            name="Anomalia no cluster",
            mode="markers",
            marker={"color": theme["alert"], "size": 9, "symbol": "x"},
        ),
        row=2,
        col=2,
    )
    for trace in fig.data:
        if trace.type == "scatter" and trace.hovertemplate is None:
            trace.hovertemplate = "%{fullData.name}<br>%{x}<br>Valor: %{y:.3f}<extra></extra>"
    headings = (
        (["Tipo de carga (referência)"] if has_load else [])
        + (["Tipo de carga (KNN)"] if "tipo_carga_previsto" in output else [])
        + ["Regime previsto", "Leituras", "Anomalias filtradas"]
    )
    fig.add_trace(
        go.Table(
            header={
                "values": headings,
                "height": 32,
                "fill_color": theme["border"],
                "font": {"color": theme["text"]},
            },
            cells={
                "values": [[] for _ in headings],
                "height": 28,
                "fill_color": theme["card"],
                "font": {"color": theme["text"]},
            },
        ),
        row=3,
        col=1,
    )
    fig.add_shape(
        type="line",
        xref="x2 domain",
        yref="y2",
        x0=0,
        x1=1,
        y0=threshold,
        y1=threshold,
        line={"dash": "dash", "color": theme["alert"]},
    )

    def frame_data(position):
        part = output.iloc[: position + 1]
        anomalies = part.loc[part["alerta_filtrado"]]
        data = [
            go.Scatter(x=part["timestamp"], y=part["consumo_base_kwh"]),
            go.Scatter(x=part["timestamp"], y=part["consumo_simulado_kwh"]),
            go.Scatter(x=anomalies["timestamp"], y=anomalies["consumo_simulado_kwh"]),
            go.Scatter(x=part["timestamp"], y=part["escore_base"]),
            go.Scatter(x=part["timestamp"], y=part["escore_simulado"]),
        ]
        for regime in regimes:
            group = part.loc[part["regime_simulado"] == regime]
            data.append(
                go.Scatter(
                    x=group["consumo_simulado_kwh"],
                    y=group["reativa_adiantada_simulada_kvarh"],
                    text=group["timestamp"].astype(str),
                )
            )
        data.append(
            go.Scatter(
                x=anomalies["consumo_simulado_kwh"], y=anomalies["reativa_adiantada_simulada_kvarh"]
            )
        )
        counts = (
            part.groupby(group_columns, dropna=False)
            .agg(leituras=("timestamp", "size"), anomalias=("alerta_filtrado", "sum"))
            .reset_index()
            .fillna("Sem referência")
        )
        data.append(
            go.Table(
                cells={
                    "values": [
                        counts[column].tolist()
                        for column in group_columns + ["leituras", "anomalias"]
                    ]
                }
            )
        )
        return data

    initial = frame_data(positions[0])
    for trace, values in zip(fig.data, initial):
        trace.update(values)
    fig.frames = [
        go.Frame(name=str(position), data=frame_data(position), traces=list(range(len(fig.data))))
        for position in positions
    ]

    def bounds(values):
        low, high = float(values.min()), float(values.max())
        padding = (high - low) * 0.05 if high > low else max(abs(high) * 0.05, 0.1)
        return [low - padding, high + padding]

    time_start, time_end = output["timestamp"].min(), output["timestamp"].max()
    time_padding = (
        (time_end - time_start) * 0.02 if time_end > time_start else pd.Timedelta(minutes=15)
    )
    time_range = [time_start - time_padding, time_end + time_padding]
    consumption_range = bounds(
        pd.concat([output["consumo_base_kwh"], output["consumo_simulado_kwh"]])
    )
    score_range = bounds(
        pd.concat([output["escore_base"], output["escore_simulado"], pd.Series([threshold])])
    )
    fig.update_xaxes(title_text="Data e hora", range=time_range, row=1, col=1)
    fig.update_yaxes(title_text="Consumo (kWh)", range=consumption_range, row=1, col=1)
    fig.update_xaxes(title_text="Data e hora", range=time_range, row=2, col=1)
    fig.update_yaxes(title_text="Escore", range=score_range, row=2, col=1)
    fig.update_xaxes(
        title_text="Consumo (kWh)", range=bounds(output["consumo_simulado_kwh"]), row=2, col=2
    )
    fig.update_yaxes(
        title_text="Reativa adiantada (kvarh)",
        range=bounds(output["reativa_adiantada_simulada_kvarh"]),
        row=2,
        col=2,
    )
    fig.update_layout(
        height=figure_height,
        hovermode="closest",
        legend={"orientation": "h", "x": 0.5, "xanchor": "center", "y": 1.08},
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "x": 0.5,
                "xanchor": "center",
                "y": 1.14,
                "active": -1,
                "showactive": False,
                "bgcolor": "#3F3F46",
                "bordercolor": "#71717A",
                "font": {"color": "#F4F4F5", "size": 14},
                "buttons": [
                    {
                        "label": "▶ Reproduzir",
                        "method": "animate",
                        "args": [
                            None,
                            {
                                "mode": "immediate",
                                "frame": {"duration": 150, "redraw": True},
                                "fromcurrent": False,
                                "transition": {"duration": 0},
                            },
                        ],
                    },
                    {
                        "label": "❚❚ Pausar",
                        "method": "animate",
                        "args": [
                            [None],
                            {
                                "mode": "immediate",
                                "frame": {"duration": 0, "redraw": True},
                                "transition": {"duration": 0},
                            },
                        ],
                    },
                ],
            }
        ],
        sliders=[
            {
                "currentvalue": {"prefix": "Até: "},
                "steps": [
                    {
                        "label": output.iloc[pos]["timestamp"].strftime("%d/%m %H:%M"),
                        "method": "animate",
                        "args": [
                            [str(pos)],
                            {
                                "mode": "immediate",
                                "frame": {"duration": 0, "redraw": True},
                                "transition": {"duration": 0},
                            },
                        ],
                    }
                    for pos in positions
                ],
            }
        ],
    )
    plot_style(fig)
    fig.update_layout(margin={"l": 70, "r": 70, "t": 100, "b": 100})
    return fig


def period_filter(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or "timestamp" not in frame:
        return frame
    first, last = frame["timestamp"].min(), frame["timestamp"].max()
    picked = st.date_input(
        "Período histórico", (first.date(), last.date()), first.date(), last.date()
    )
    if isinstance(picked, tuple) and len(picked) == 2:
        return frame[
            frame["timestamp"].between(
                pd.Timestamp(picked[0]),
                pd.Timestamp(picked[1]) + timedelta(days=1),
                inclusive="left",
            )
        ]
    return frame


def overview(frame: pd.DataFrame) -> None:
    if frame.empty:
        st.info("Não há resultados disponíveis no período selecionado.")
        return
    severity = alert_severity(frame)
    alert_count = int((severity == "Atenção").sum() + (severity == "Crítico").sum())
    classified_count = int(severity.isin(["Normal", "Atenção", "Crítico"]).sum())
    cards = st.columns(4)
    cards[0].metric("Leituras no período", f"{len(frame):,}".replace(",", "."))
    cards[1].metric(
        "Leituras para investigar",
        f"{alert_count:,}".replace(",", ".") if classified_count else "—",
        help="Leituras consideradas incomuns após o filtro de transições entre regimes.",
    )
    cards[2].metric(
        "Proporção de leituras incomuns",
        f"{100 * alert_count / classified_count:.2f}%" if classified_count else "—",
    )
    consumption = frame.get("energy_consumption_kwh")
    cards[3].metric(
        "Consumo médio / leitura",
        f"{consumption.mean():.2f} kWh" if consumption is not None else "Indisponível",
    )
    left, right = st.columns([2.1, 1])
    with left, st.container(border=True):
        st.subheader("Consumo ao longo do período")
        st.caption("Média diária de consumo por leitura de 15 minutos")
        if consumption is not None:
            daily = (
                frame.set_index("timestamp")["energy_consumption_kwh"]
                .resample("D")
                .mean()
                .dropna()
                .reset_index()
            )
            fig = px.line(
                daily,
                x="timestamp",
                y="energy_consumption_kwh",
                labels={"timestamp": "Data", "energy_consumption_kwh": "Média por leitura (kWh)"},
            )
            fig.update_traces(
                line={"color": theme["energy"], "width": 2},
                hovertemplate="Data: %{x|%d/%m/%Y}<br>Consumo médio: %{y:.2f} kWh por leitura<extra></extra>",
            )
            plot_style(fig)
            fig.update_layout(showlegend=False, height=360)
            fig.update_xaxes(title_text=None, automargin=True, nticks=6)
            fig.update_yaxes(title_text="kWh por leitura", automargin=True)
            st.plotly_chart(fig, width="stretch", theme=None)
    with right, st.container(border=True):
        st.subheader("Perfis de consumo")
        st.caption("Como as leituras se distribuem entre os perfis identificados pelo modelo")
        if "cluster_operational_profile" in frame:
            shares = (
                frame["cluster_operational_profile"]
                .value_counts()
                .rename_axis("Regime")
                .reset_index(name="Leituras")
            )
            fig = px.pie(
                shares,
                names="Regime",
                values="Leituras",
                hole=0.65,
                color_discrete_sequence=theme["regimes"],
            )
            st.plotly_chart(plot_style(fig), width="stretch", theme=None)
        else:
            st.info("Os resultados não incluem nomes de regimes.")
    with st.container(border=True):
        st.markdown("#### Tipos de carga previstos pelo KNN")
        st.caption(
            "O classificador supervisionado estima Light_Load, Medium_Load e Maximum_Load "
            "a partir das leituras do período. Essas previsões diferem dos regimes elétricos "
            "e dos rótulos históricos originais."
        )
        if not usable(audit, "Base preparada", "Modelo", "Modelo supervisionado"):
            status_warning(audit, "Base preparada", "Modelo", "Modelo supervisionado")
            st.info("O gráfico precisa da base preparada e dos dois modelos disponíveis.")
        else:
            try:
                with st.spinner("Calculando as previsões do período..."):
                    predictions = cached_load_predictions(
                        tuple(frame["timestamp"]),
                        versions[4],
                        versions[2],
                        SUPERVISED_MODEL_PATH.stat().st_mtime_ns,
                    )
                if predictions.empty:
                    st.info("Não há leituras correspondentes na base preparada.")
                else:
                    counts = (
                        predictions.value_counts()
                        .reindex(["Light_Load", "Medium_Load", "Maximum_Load"], fill_value=0)
                        .rename_axis("Tipo de carga previsto")
                        .reset_index(name="Leituras")
                    )
                    chart = px.bar(
                        counts,
                        x="Tipo de carga previsto",
                        y="Leituras",
                        color="Tipo de carga previsto",
                        color_discrete_sequence=theme["regimes"],
                    )
                    plot_style(chart)
                    chart.update_layout(showlegend=False, height=330)
                    chart.update_xaxes(automargin=True)
                    chart.update_yaxes(automargin=True)
                    st.plotly_chart(chart, width="stretch", theme=None)
                    st.caption(
                        f"{len(predictions):,} leituras classificadas pelo KNN no período selecionado."
                    )
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                st.error(f"Não foi possível calcular os tipos de carga: {error}")
    st.caption("Leituras incomuns merecem investigação; não indicam necessariamente uma falha.")
    if classified_count < len(frame):
        st.caption(
            f"{len(frame) - classified_count} leituras sem classificação foram excluídas da taxa de alertas."
        )
    report = pd.DataFrame(
        {
            "leituras": [len(frame)],
            "leituras_classificadas": [classified_count],
            "alertas_filtrados": [alert_count if classified_count else None],
            "inicio": [frame.timestamp.min()],
            "fim": [frame.timestamp.max()],
        }
    )
    st.download_button(
        "Baixar resumo do período",
        report.to_csv(index=False).encode("utf-8-sig"),
        "resumo_periodo.csv",
        "text/csv",
    )


def monitoring(frame: pd.DataFrame) -> None:
    st.subheader("Monitoramento temporal")
    if frame.empty:
        st.info("Sem dados para o período selecionado.")
        return
    choices = {
        "Consumo (kWh)": "energy_consumption_kwh",
        "Energia reativa atrasada (kvarh)": "lagging_reactive_energy_kvarh",
        "Energia reativa adiantada (kvarh)": "leading_reactive_energy_kvarh",
        "Escore de anomalia": "anomaly_score",
    }
    choices = {label: col for label, col in choices.items() if col in frame}
    if not choices:
        st.info("Nenhuma medida reconhecida foi encontrada.")
        return
    first_day = frame["timestamp"].min().date()
    last_day = frame["timestamp"].max().date()
    initial_start = max(first_day, last_day - timedelta(days=6))
    selected = st.date_input(
        "Janela detalhada do monitoramento",
        value=(initial_start, last_day),
        min_value=first_day,
        max_value=last_day,
        key=f"monitor_window_{first_day}_{last_day}",
        help="A janela inicial mostra os últimos sete dias do período histórico selecionado.",
    )
    if not isinstance(selected, tuple) or len(selected) != 2:
        st.info("Selecione as datas inicial e final para visualizar o gráfico.")
        return
    data = frame.loc[
        frame["timestamp"].between(
            pd.Timestamp(selected[0]),
            pd.Timestamp(selected[1]) + timedelta(days=1),
            inclusive="left",
        )
    ].copy()
    if data.empty:
        st.info("Não há leituras nessa janela. Escolha outro período.")
        return
    label = st.selectbox("Medida", list(choices))
    kept, suppressed = alert_masks(data)
    show = st.multiselect(
        "Destacar no gráfico", ["Mantidos", "Suprimidos"], default=["Mantidos", "Suprimidos"]
    )
    only_alerts = st.toggle("Exibir somente alertas", value=False)
    st.caption(
        f"Janela: {selected[0]:%d/%m/%Y} a {selected[1]:%d/%m/%Y} · "
        f"{len(data):,} leituras · {int(kept.sum())} alertas mantidos · {int(suppressed.sum())} suprimidos."
    )
    with st.container(border=True):
        long_window = (selected[1] - selected[0]).days >= 14
        if long_window:
            line_data = (
                data.set_index("timestamp")[[choices[label]]]
                .resample("h")
                .mean()
                .dropna()
                .reset_index()
            )
        else:
            line_data = data
        fig = px.line(
            line_data,
            x="timestamp",
            y=choices[label],
            labels={"timestamp": "Data e hora", choices[label]: label},
            render_mode="svg",
        )
        fig.update_traces(
            line={"color": theme["energy"], "width": 1.5},
            visible=not only_alerts,
            name="Média horária" if long_window else "Leituras",
        )
        for name, mask, color, symbol in (
            ("Mantidos", kept, theme["alert"], "triangle-up"),
            ("Suprimidos", suppressed, theme["suppressed"], "circle"),
        ):
            alerts = data.loc[mask]
            if name not in show or alerts.empty:
                continue
            fig.add_scatter(
                x=alerts["timestamp"],
                y=alerts[choices[label]],
                mode="markers",
                name=f"Alertas {name.lower()}",
                marker={
                    "color": color,
                    "size": 14,
                    "symbol": symbol,
                    "line": {"color": theme["card"], "width": 2},
                },
                hovertemplate=f"{name}<br>Data: %{{x|%d/%m/%Y %H:%M}}<br>{label}: %{{y:.3f}}<extra></extra>",
            )
        st.plotly_chart(plot_style(fig), width="stretch", theme=None)
        st.caption(
            "Triângulo vermelho: alerta mantido. Círculo cinza: alerta bruto suprimido pelo filtro. "
            + (
                "Linha: média horária; pontos: leituras individuais."
                if long_window
                else "Linha: leituras individuais de 15 minutos."
            )
        )
        if not any(
            (name in show and bool(mask.any()))
            for name, mask in (("Mantidos", kept), ("Suprimidos", suppressed))
        ):
            st.info(
                "Nenhum alerta das categorias selecionadas nesta janela. Amplie o período ou ajuste os tipos destacados."
            )
    themed_dataframe(data.tail(100), width="stretch", hide_index=True)


def alerts_view(frame: pd.DataFrame) -> None:
    st.subheader("Alertas e transições")
    st.caption("Compare os alertas antes e depois do filtro. Fronteira não é sinônimo de falha.")
    if frame.empty or "is_anomaly_raw" not in frame or "is_anomaly" not in frame:
        st.info("Os resultados com indicadores bruto e filtrado ainda não estão disponíveis.")
        return
    raw = frame["is_anomaly_raw"].fillna(False).astype(bool)
    filtered, suppressed = alert_masks(frame)
    cards = st.columns(3)
    cards[0].metric("Alertas brutos", int(raw.sum()))
    cards[1].metric("Alertas mantidos", int(filtered.sum()))
    cards[2].metric("Suprimidos pelo filtro", int(suppressed.sum()))
    counts = daily_alert_counts(frame)
    daily_long = counts.melt(
        id_vars="timestamp",
        value_vars=["Mantidos", "Suprimidos"],
        var_name="Situação",
        value_name="Alertas",
    )
    with st.container(border=True):
        st.markdown("#### Alertas por dia")
        st.caption(
            "Contagem diária por situação; o filtro separa os alertas brutos em mantidos e suprimidos."
        )
        fig = px.bar(
            daily_long,
            x="timestamp",
            y="Alertas",
            color="Situação",
            color_discrete_map={"Mantidos": theme["alert"], "Suprimidos": theme["suppressed"]},
            labels={"timestamp": "Data"},
        )
        st.plotly_chart(plot_style(fig), width="stretch", theme=None)
    mode = st.radio("Exibir", ["Mantidos", "Brutos", "Suprimidos"], horizontal=True)
    mask = {"Mantidos": filtered, "Brutos": raw, "Suprimidos": suppressed}[mode]
    columns = [
        c
        for c in (
            "timestamp",
            "cluster_operational_profile",
            "energy_consumption_kwh",
            "anomaly_score",
            "regime_boundary",
            "is_anomaly_raw",
            "is_anomaly",
            "reference_load_type",
        )
        if c in frame
    ]
    selected = frame.loc[mask, columns].sort_values("timestamp", ascending=False)
    themed_dataframe(selected, width="stretch", hide_index=True)
    st.download_button(
        "Baixar seleção em CSV",
        selected.to_csv(index=False).encode("utf-8-sig"),
        "alertas.csv",
        "text/csv",
    )


def project_view() -> None:
    """Introduce the problem, objective and scope of the project."""
    st.subheader("Apresentação do projeto")
    st.markdown(
        "Este projeto acadêmico investiga como a análise de dados pode ajudar a compreender "
        "o comportamento energético de uma indústria siderúrgica. A proposta é identificar "
        "padrões recorrentes de operação e destacar leituras incomuns que possam orientar "
        "uma investigação por analistas e equipes de operação."
    )
    st.markdown("### O que foi desenvolvido")
    st.markdown(
        "O trabalho percorre a análise exploratória, a preparação dos dados, a comparação "
        "de modelos e a revisão dos resultados. A segmentação não supervisionada procura "
        "perfis elétricos semelhantes; a detecção de anomalias ordena leituras pela sua "
        "atipicidade. Uma classificação supervisionada de tipo de carga foi estudada como "
        "tarefa complementar."
    )
    st.markdown("### Propósito e limites")
    st.markdown(
        "O painel permite conhecer o estudo, explorar os resultados e testar cenários. "
        "Ele apresenta uma análise histórica: os nomes dos regimes e a utilidade dos alertas "
        "ainda dependem de validação operacional. Uma leitura incomum não confirma uma falha."
    )
    st.markdown("### Navegue pelo projeto")
    st.markdown(
        "**Visão geral:** conheça os dados, as descobertas, as métricas e os modelos.  \n"
        "**Cenários:** execute simulações com leituras sintéticas, históricas ou enviadas por CSV.  \n"
        "**Artefatos:** consulte os arquivos publicados e sua integridade."
    )


def study_evidence(metrics: dict) -> None:
    """Provide context and explain the evidence supporting the published results."""
    st.subheader("Dados e trajetória da análise")
    a, b, c = st.columns(3)
    a.metric("Base histórica", "35.040 leituras", "a cada 15 minutos")
    b.metric("Período estudado", "2018", "uma instalação industrial")
    c.metric("Hipótese principal", "3 regimes", "perfis elétricos")
    st.caption(
        "Fonte: [Steel Industry Energy Consumption — UCI](https://archive.ics.uci.edu/"
        "dataset/851/steel+industry+energy+consumption), licença CC BY 4.0. "
        "Os indicadores acima descrevem a base completa. O filtro de período está disponível "
        "na área principal de Consumo e regimes e Leituras e alertas."
    )

    st.markdown("### Como o estudo foi realizado")
    stages = [
        (
            "01 · Exploração",
            (
                "Verificamos qualidade, distribuições, relações e padrões de calendário. "
                "PCA e t-SNE ajudaram a visualizar a estrutura; não definiram os grupos."
            ),
        ),
        (
            "02 · Preparação",
            (
                "Corrigimos a convenção de meia-noite e separamos o ano em treino "
                "(jan–ago), validação (set–out) e teste histórico (nov–dez). Transformações aprendidas "
                "usam apenas o treino."
            ),
        ),
        (
            "03 · Modelagem",
            (
                "Comparamos K-Means e misturas gaussianas para três grupos. "
                "O K-Means elétrico foi selecionado por estabilidade, tamanho dos grupos e silhueta. "
                "O Isolation Forest ordena leituras por atipicidade."
            ),
        ),
        (
            "04 · Revisão",
            (
                "Comparamos períodos, avaliamos alertas em mudanças de regime e "
                "registramos hipóteses e decisões que dependem da equipe e da operação."
            ),
        ),
    ]
    for title, description in stages:
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.write(description)

    st.markdown("### O que encontramos")
    validation = metrics.get("validacao", {})
    test = metrics.get("teste", {})
    filter_test = metrics.get("filtro_transicao", {}).get("por_particao", {}).get("test", {})
    a, b, c = st.columns(3)
    a.metric(
        "Silhueta · validação",
        f"{validation['silhouette']:.3f}" if "silhouette" in validation else "—",
    )
    b.metric(
        "Silhueta · teste histórico", f"{test['silhouette']:.3f}" if "silhouette" in test else "—"
    )
    before = filter_test.get("alertas_sem_filtro")
    after = filter_test.get("alertas_com_filtro")
    c.metric(
        "Alertas no teste · antes → depois",
        f"{int(before)} → {int(after)}" if before is not None and after is not None else "—",
    )
    st.caption(
        "A silhueta resume a separação e a compactação dos grupos; valores maiores indicam "
        "melhor separação nesse espaço. O filtro remove alertas em fronteiras de regime; "
        "o resultado não mede falhas detectadas. Métricas referentes aos períodos completos."
    )
    st.markdown(
        "Os perfis foram chamados **ocioso indutivo**, **ocioso capacitivo** e **produção**. "
        "Esses nomes são interpretações das medições e aguardam confirmação operacional. "
        "O número três foi definido pela quantidade de categorias de `Load_Type`; os valores "
        "dessas categorias não foram usados para ajustar os modelos não supervisionados."
    )
    st.info(
        "**Rótulos originais e perfis descobertos:** `Load_Type` tem forte relação com "
        "o calendário, compatível com faixas tarifárias. Não foi confirmado como seus "
        "rótulos foram atribuídos ou se cada leitura recebeu validação humana. Os clusters "
        "descrevem semelhanças elétricas e não correspondem automaticamente a esses rótulos. "
        "Seus nomes precisam de validação pela equipe operacional; os três grupos e os dados "
        "de uma instalação em 2018 não garantem a cobertura de todos os estados possíveis."
    )
    st.warning(
        "A EDA examinou todo o ano e a revisão consultou o teste histórico; por isso, "
        "o teste não é plenamente independente. Sem rótulos de falha, não podemos medir "
        "a precisão do detector nem garantir que os alertas suprimidos sejam irrelevantes."
    )
    st.markdown("### Guia de interpretação")
    data_tab, metrics_tab, alerts_tab, regimes_tab = st.tabs(
        ["Dados e descobertas", "Métricas", "Alertas", "Regimes e cargas"]
    )
    with data_tab:
        st.caption("Campos da base original; cada linha representa um intervalo de 15 minutos.")
        dictionary = pd.DataFrame(
            [
                ("date", "Fim do intervalo de medição; a meia-noite é corrigida na preparação."),
                ("Usage_kWh", "Energia ativa consumida no intervalo, em kWh."),
                ("Lagging_Current_Reactive.Power_kVarh", "Energia reativa atrasada, em kVarh."),
                ("Leading_Current_Reactive_Power_kVarh", "Energia reativa adiantada, em kVarh."),
                ("CO2(tCO2)", "Medida de CO₂ da fonte; a unidade requer confirmação."),
                ("Lagging_Current_Power_Factor", "Fator de potência atrasado, de 0 a 100%."),
                ("Leading_Current_Power_Factor", "Fator de potência adiantado, de 0 a 100%."),
                ("NSM", "Segundos transcorridos desde a meia-noite."),
                ("WeekStatus", "Indica dia útil ou fim de semana."),
                ("Day_of_week", "Dia da semana associado ao intervalo."),
                ("Load_Type", "Categoria de carga da fonte, usada como referência externa."),
            ],
            columns=["Campo", "Significado"],
        )
        themed_dataframe(dictionary, hide_index=True, width="stretch")
        st.markdown(
            "**Descobertas da EDA:** a mediana de consumo é 7,60 kWh em dias úteis e "
            "3,46 kWh nos fins de semana; consumo e CO₂ têm correlação de Pearson de "
            "aproximadamente 0,99. A média e a mediana descrevem aspectos diferentes, "
            "e a correlação não explica a causa dos padrões. Esses valores se referem à base completa."
        )
        st.markdown(
            "**Preparação:** a mediana de consumo na validação é 23,4% menor que no treino. "
            "O modelo principal exclui calendário e CO₂; o detector usa o horário como contexto."
        )
    with metrics_tab:
        st.markdown(
            "**Silhueta:** resume compactação e separação dos grupos; quanto maior, melhor "
            "nesse espaço de variáveis.  \n"
            "**ARI de bootstrap:** compara agrupamentos entre reamostragens; valores próximos "
            "de 1 indicam maior estabilidade, não validade operacional.  \n"
            "**F1 macro:** média do F1 entre classes de `Load_Type`; avalia a classificação "
            "supervisionada, não a detecção de falhas."
        )
    with alerts_tab:
        st.markdown("#### Do escore ao alerta")
        st.markdown(
            "O Isolation Forest calcula um escore para cada leitura. No modelo publicado, "
            "um escore maior indica maior atipicidade; ele não é uma probabilidade de falha. "
            "O limiar foi definido no percentil 99 dos escores da validação, como uma "
            "premissa de aproximadamente 1% de alertas brutos nesse período."
        )
        threshold = metrics.get("anomalia", {}).get("limiar")
        if threshold is not None:
            st.caption(f"Limiar publicado: {threshold:.4f}. A taxa pode variar em outros períodos.")
        alert_dictionary = pd.DataFrame(
            [
                (
                    "Alerta bruto",
                    "O escore é igual ou superior ao limiar, antes do filtro de transição.",
                ),
                (
                    "Fronteira de regime",
                    "O regime difere do da leitura vizinha anterior ou seguinte, respeitando a continuidade temporal.",
                ),
                (
                    "Alerta mantido / filtrado",
                    "O alerta bruto permanece após o filtro; é apresentado para investigação.",
                ),
                (
                    "Alerta suprimido",
                    "O alerta bruto ocorre em uma fronteira e é retirado pelo filtro ativo; continua disponível para auditoria.",
                ),
                (
                    "Normal",
                    "No painel, uma leitura com indicador filtrado falso recebe esse rótulo; isso não comprova ausência de falha.",
                ),
                (
                    "Atenção",
                    "Rótulo de apresentação para um alerta mantido quando o artefato não informa severidade própria.",
                ),
                (
                    "Sem classificação",
                    "O indicador necessário não está disponível; a leitura fica fora da taxa de alertas classificados.",
                ),
            ],
            columns=["Termo", "Significado no projeto"],
        )
        themed_dataframe(alert_dictionary, hide_index=True, width="stretch")
        st.markdown(
            "**Exemplo:** se uma leitura ultrapassa o limiar fora de uma fronteira, o alerta "
            "é bruto e mantido. Se ultrapassa o limiar em uma fronteira, o alerta é bruto "
            "e suprimido pelo filtro. Uma leitura abaixo do limiar não gera alerta bruto."
        )
        st.caption(
            "O filtro usa também a leitura seguinte e pode exigir espera de até 15 minutos. "
            "Ele pode suprimir eventos relevantes; os alertas exigem avaliação operacional."
        )
    with regimes_tab:
        st.markdown("**Regimes elétricos identificados pelo K-Means**")
        themed_dataframe(
            pd.DataFrame(
                [
                    (
                        "Ocioso indutivo",
                        "Baixo consumo com características indutivas; associado a períodos longos de baixa atividade.",
                    ),
                    (
                        "Ocioso capacitivo",
                        "Baixo consumo com características capacitivas; observado também em pausas de produção.",
                    ),
                    (
                        "Produção",
                        "Perfil de maior consumo elétrico, interpretado como atividade produtiva.",
                    ),
                ],
                columns=["Regime", "Interpretação"],
            ),
            hide_index=True,
            width="stretch",
        )
        st.caption("Os nomes são interpretações e precisam de validação operacional.")
        st.markdown("**Tipos de carga da fonte — `Load_Type`**")
        themed_dataframe(
            pd.DataFrame(
                [
                    ("Light_Load", "Categoria de carga leve."),
                    ("Medium_Load", "Categoria de carga média."),
                    ("Maximum_Load", "Categoria de carga máxima."),
                ],
                columns=["Rótulo", "Significado"],
            ),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "A relação com o calendário é compatível com faixas tarifárias, mas a origem dos "
            "rótulos e eventual validação humana por leitura não foram confirmadas. Os tipos "
            "não correspondem automaticamente aos regimes elétricos. O KNN os prevê em tarefa separada."
        )


def general_view(frame: pd.DataFrame, metrics: dict, section: str) -> None:
    """Show one part of the analysis at a time."""
    if section == "Dados e descobertas":
        study_evidence(metrics)
        return
    if section == "Modelos e avaliação":
        models_view(metrics)
        return
    if section == "Leituras e alertas":
        st.caption("Os gráficos e as contagens seguem o período escolhido acima.")
        monitoring(frame)
        st.divider()
        alerts_view(frame)
        return

    st.subheader("Resumo operacional")
    st.caption(
        "Resumo do consumo de uma indústria siderúrgica em 2018. "
        "Use o filtro acima para escolher o período."
    )
    overview(frame)

    with st.container(border=True):
        st.markdown("#### Entenda os dados e os modelos")
        st.markdown(
            dedent("""\
            A base reúne medições de uma indústria siderúrgica em 2018, registradas a cada
            15 minutos. O painel apresenta resultados históricos: não está conectado a sensores em tempo real.

            **Consumo de energia (kWh):** energia registrada em cada intervalo de 15 minutos.
            Na visão geral, o gráfico mostra a média das leituras de cada dia, não o total diário.

            **Regimes operacionais:** o K-Means agrupa leituras com características elétricas
            semelhantes, sem receber exemplos rotulados de regimes. Os três perfis encontrados foram
            chamados de *ocioso indutivo*, *ocioso capacitivo* e *produção*. Os nomes são interpretações
            dos dados e ainda precisam de validação operacional.

            **Escore de anomalia:** o Isolation Forest atribui uma pontuação de comportamento
            incomum a cada leitura. Quanto maior o escore, mais atípica ela é para o modelo;
            esse valor não é uma probabilidade de falha. O limiar foi calibrado para sinalizar
            1% das leituras na validação, e não garante essa proporção em outros períodos.

            **Tipo de carga (`Load_Type`):** categoria original da base, relacionada à tabela
            tarifária por horário. É diferente do regime elétrico e não foi usada para treinar
            os modelos não supervisionados. O KNN, descrito em Modelos e avaliação, é uma comparação
            supervisionada separada para classificar esse tipo de carga.""")
        )
        st.markdown("#### Tipos de carga da base")
        st.markdown(
            """- **Light_Load:** carga leve, a categoria de menor carga da base.
- **Medium_Load:** carga média.
- **Maximum_Load:** carga máxima.

Essas categorias têm forte relação com o calendário, compatível com faixas tarifárias.
Não foi confirmado como os rótulos foram atribuídos nem se houve validação humana de cada
leitura. Os regimes elétricos não correspondem automaticamente a eles: seus nomes precisam
de confirmação operacional, e três grupos não garantem representar todos os estados possíveis."""
        )
        if "reference_load_type" in frame and frame["reference_load_type"].notna().any():
            load_counts = frame["reference_load_type"].value_counts()
            st.caption("Distribuição dos tipos de carga originais no período selecionado")
            for column, (label, name) in zip(
                st.columns(3),
                (
                    ("Carga leve", "Light_Load"),
                    ("Carga média", "Medium_Load"),
                    ("Carga máxima", "Maximum_Load"),
                ),
            ):
                column.metric(label, f"{load_counts.get(name, 0):,}".replace(",", "."))
        else:
            st.caption("Os tipos de carga de referência não estão disponíveis neste período.")
        st.markdown("#### Como interpretar os alertas")
        st.markdown(
            dedent("""\
            - **Brutos:** leituras cujo escore ultrapassou o limiar do detector.
            - **Mantidos:** alertas brutos que permanecem após o filtro; são as leituras exibidas
              como incomuns nos indicadores principais.
            - **Suprimidos:** alertas brutos retirados pelo filtro em fronteiras de mudança de regime.

            Uma leitura incomum pode justificar investigação, mas não confirma uma falha. Da mesma
            forma, a supressão de um alerta não prova que a leitura seja normal.""")
        )
        st.markdown("#### Como usar esta análise")
        st.markdown(
            dedent("""\
            1. Escolha o período histórico acima e acesse **Leituras e alertas**
               para examinar uma janela mais curta com detalhe.
            2. Nessa seção, selecione a medida e os tipos de alerta que deseja destacar. Para janelas longas,
               a linha mostra médias horárias; os pontos de alerta continuam sendo leituras individuais.
            3. Em **Alertas e transições**, compare as contagens e escolha quais registros visualizar
               ou baixar. A seção **Cenários** permite testar alterações simuladas nas leituras.""")
        )


def models_view(metrics: dict) -> None:
    st.subheader("Modelos e avaliação")
    st.caption(
        "Cada modelo responde a uma pergunta diferente. O tipo de carga exibido nas tabelas é um rótulo da fonte, não uma previsão do K-Means."
    )
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("#### K-Means · regimes")
        st.write(
            "Não supervisionado: agrupa leituras por variáveis elétricas em três regimes. Não usa os valores de `Load_Type` no ajuste. É aplicado no monitoramento e no replay; os nomes dos regimes precisam de confirmação operacional."
        )
        val = metrics.get("validacao", {})
        test = metrics.get("teste", {})
        a, b = st.columns(2)
        a.metric("Silhueta · validação", f"{val['silhouette']:.3f}" if "silhouette" in val else "—")
        b.metric("Silhueta · teste", f"{test['silhouette']:.3f}" if "silhouette" in test else "—")
        st.caption(
            "ARI médio de bootstrap na validação: "
            + (f"{val['ari_bootstrap_media']:.3f}" if "ari_bootstrap_media" in val else "—")
            + ". A estabilidade mede repetibilidade dos grupos."
        )
    with right, st.container(border=True):
        st.markdown("#### Isolation Forest · atipicidade")
        st.write(
            "Não supervisionado: atribui um escore de atipicidade às leituras. No painel e no replay, o escore é comparado ao limiar e alertas em fronteiras de regime são filtrados. O escore não é probabilidade de falha."
        )
        anomaly = metrics.get("anomalia", {})
        a, b = st.columns(2)
        a.metric("Limiar de escore", f"{anomaly['limiar']:.4f}" if "limiar" in anomaly else "—")
        b.metric(
            "Meta bruta · validação",
            f"{100 * anomaly['taxa_alerta_premissa']:.1f}%"
            if "taxa_alerta_premissa" in anomaly
            else "—",
        )
    with st.container(border=True):
        st.markdown("#### KNN supervisionado · `Load_Type`")
        st.write(
            "Supervisionado: o notebook 03 seleciona um classificador de `Load_Type` pela validação e publica o modelo para uso experimental no replay. Os rótulos originais são exibidos separadamente quando disponíveis. GMM e Extra Trees são alternativas experimentais."
        )
        st.caption(
            "Resultado registrado no notebook 03: F1 macro de 0,919 na validação e 0,593 "
            "no teste histórico. A diferença entre períodos exige investigação."
        )
        st.caption(
            "O teste é retrospectivo: a EDA já examinou o ano inteiro. Não há rótulos de falha para medir a precisão do Isolation Forest."
        )
    metrics_tab, csv_tab = st.tabs(["Métricas publicadas", "Aplicar modelo a CSV"])
    with metrics_tab:
        st.caption("Metadados de avaliação publicados pelo notebook 03.")
        st.json(metrics or {})
    with csv_tab:
        st.caption(
            "Use as colunas da base UCI; `Load_Type`, se presente, é ignorado. "
            "As previsões usam o modelo publicado sem reajustá-lo."
        )
        status_warning(audit, "Modelo")
        upload = st.file_uploader(
            "Arquivo CSV para aplicação direta", type="csv", disabled=not usable(audit, "Modelo")
        )
        if upload is not None:
            try:
                prediction = ArtifactStore().model().predict(pd.read_csv(upload))
                themed_dataframe(prediction, width="stretch", hide_index=True)
            except (OSError, ValueError, KeyError, TypeError, NotImplementedError) as error:
                st.error(f"Não foi possível aplicar o modelo: {error}")


def scenario_view(audit: pd.DataFrame, versions: tuple[int, ...]) -> None:
    st.subheader("Laboratório de cenários")
    st.caption(
        "Defina um período, gere ou carregue as leituras e observe a resposta dos modelos ao longo do tempo."
    )
    st.warning(
        "Simulação de sensibilidade: combinações artificiais podem não ser fisicamente possíveis e não são falhas confirmadas."
    )
    status_warning(audit, "Base preparada", "Preparação", "Modelo")
    if not usable(audit, "Base preparada", "Preparação", "Modelo"):
        return
    try:
        prepared = cached_prepared(versions[4])
        validation = prepared.loc[prepared[pp.SPLIT_COLUMN] == "validation"]
        days = sorted((validation[pp.TIMESTAMP_COLUMN] - pp.EXPECTED_FREQUENCY).dt.date.unique())
        if not days:
            st.info("A base preparada não contém validação.")
            return
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Não foi possível ler a base preparada do notebook 02: {error}")
        return
    with st.container(border=True):
        st.markdown("#### Simulação por período")
        st.caption(
            "As variações são aplicadas proporcionalmente a cada leitura do intervalo. O replay usa os mesmos K-Means, Isolation Forest e filtro de transição do modelo publicado."
        )
        source_choice = st.radio(
            "Fonte do replay",
            ["Gerar série sintética (NumPy)", "CSV histórico", "Validação histórica (2018)"],
            horizontal=True,
        )
        timeline_frame = prepared
        timeline_days = days
        validation_only = True
        if source_choice.startswith("Gerar"):
            generated_period = st.date_input(
                "Datas da série sintética",
                value=(pd.Timestamp("2019-01-01").date(), pd.Timestamp("2019-01-03").date()),
                min_value=pd.Timestamp.min.date() + timedelta(days=1),
                max_value=pd.Timestamp.max.date() - timedelta(days=1),
                help="As datas definem a série de 15 minutos. O NumPy amostra perfis de 2018 por horário e adiciona pequena variação aleatória reprodutível.",
            )
            if not isinstance(generated_period, tuple) or len(generated_period) != 2:
                st.info("Selecione a data inicial e final da série sintética.")
                return
            synthetic_seed = st.number_input("Semente aleatória", min_value=0, value=42, step=1)
            timeline_days = [generated_period[0], generated_period[1]]
            validation_only = False
            st.caption(
                "Série sintética: útil para teste de sensibilidade e calendário; não substitui dados reais de outro ano."
            )
        if source_choice.startswith("CSV"):
            upload = st.file_uploader(
                "CSV histórico de outro ano",
                type="csv",
                key="generalization_csv",
                help="Envie o layout UCI original ou colunas snake_case. O arquivo deve ter leituras consecutivas de 15 minutos e não é usado para retreinar o modelo.",
            )
            if upload is None:
                st.info(
                    "Envie um CSV de outro ano para avaliar a generalização do modelo congelado."
                )
                return
            try:
                timeline_frame = prepare_generalization_frame(pd.read_csv(upload))
                timeline_days = sorted(timeline_frame[pp.TIMESTAMP_COLUMN].dt.date.unique())
                validation_only = False
                st.caption(
                    f"Avaliação fora da amostra: {timeline_frame[pp.TIMESTAMP_COLUMN].min():%d/%m/%Y} a {timeline_frame[pp.TIMESTAMP_COLUMN].max():%d/%m/%Y} · {len(timeline_frame):,} leituras."
                )
            except (OSError, ValueError, KeyError, TypeError) as error:
                st.error(f"O CSV não pode ser usado para avaliação de generalização: {error}")
                return
        with st.form("timeline_scenario_form"):
            initial_end = min(timeline_days[-1], timeline_days[0] + timedelta(days=2))
            period: tuple[date, date]
            if source_choice.startswith("Gerar"):
                period = (timeline_days[0], timeline_days[-1])
                st.caption(f"Período do replay: {period[0]:%d/%m/%Y} a {period[1]:%d/%m/%Y}")
            else:
                selected_period = st.date_input(
                    "Período do replay",
                    value=(timeline_days[0], initial_end),
                    min_value=timeline_days[0],
                    max_value=timeline_days[-1],
                    key=f"timeline_period_{source_choice}_{timeline_days[0]}_{timeline_days[-1]}",
                    help="O período deve estar dentro das datas disponíveis na fonte selecionada.",
                )
                if not isinstance(selected_period, tuple) or len(selected_period) != 2:
                    st.info("Selecione a data inicial e final do replay.")
                    return
                period = (selected_period[0], selected_period[1])
            a, b, c = st.columns(3)
            usage_change = a.number_input("Variação no consumo (%)", value=20.0, step=5.0)
            reactive_change = b.number_input(
                "Variação na reativa adiantada (%)", value=0.0, step=5.0
            )
            factor_change = c.number_input("Variação no fator atrasado (%)", value=0.0, step=5.0)
            max_frames = st.select_slider(
                "Resolução da animação",
                options=[48, 96, 192, 384],
                value=96,
                help="Mais quadros preservam mais leituras, mas tornam o replay mais lento.",
            )
            run_timeline = st.form_submit_button("Carregar dados para simulação", type="primary")
        if run_timeline:
            if not isinstance(period, tuple) or len(period) != 2:
                st.info("Selecione a data inicial e final do replay.")
            else:
                try:
                    if source_choice.startswith("Gerar"):
                        timeline_frame = generate_synthetic_generalization_frame(
                            prepared, start=period[0], end=period[1], seed=synthetic_seed
                        )
                    bundle = ArtifactStore().model()
                    supervised_path = (
                        PREPARED_PATH.parent.parent.parent
                        / "models"
                        / "supervised_load_type.joblib"
                    )
                    supervised_model = (
                        joblib.load(supervised_path)
                        if usable(audit, "Modelo supervisionado") and supervised_path.exists()
                        else None
                    )
                    output = timeline_scenario(
                        bundle,
                        timeline_frame,
                        start=period[0],
                        end=period[1],
                        variations={
                            pp.USAGE: usage_change,
                            pp.LEADING_KVARH: reactive_change,
                            pp.LAGGING_PF: factor_change,
                        },
                        validation_only=validation_only,
                        supervised_model=supervised_model,
                    )
                    st.session_state["timeline_scenario_results"] = (
                        output,
                        bundle.anomaly_threshold,
                        max_frames,
                        source_choice,
                    )
                except (OSError, ValueError, KeyError, TypeError) as error:
                    st.error(f"Não foi possível executar o replay: {error}")
    st.markdown("#### Resultados da simulação")
    if "timeline_scenario_results" in st.session_state:
        output, threshold, max_frames, result_source = st.session_state["timeline_scenario_results"]
        if not result_source.startswith("Validação"):
            st.warning(
                "Resultado fora da amostra: ele mostra como o modelo de 2018 reage a esta série; não mede precisão de falha sem rótulos independentes."
            )
        a, b, c, d = st.columns(4)
        a.metric("Leituras simuladas", f"{len(output):,}".replace(",", "."))
        b.metric("Alertas brutos", int(output["alerta_bruto"].sum()))
        c.metric("Alertas após filtro", int(output["alerta_filtrado"].sum()))
        d.metric("Maior mudança de escore", f"{output['diferenca_escore'].abs().max():.4f}")
        if "tipo_carga_previsto" in output:
            st.markdown("##### Tipo de carga previsto · KNN supervisionado")
            predicted_counts = output["tipo_carga_previsto"].value_counts()
            for column, label in zip(st.columns(3), ("Light_Load", "Medium_Load", "Maximum_Load")):
                column.metric(label, int(predicted_counts.get(label, 0)))
            st.caption(
                "Previsões para as leituras simuladas, no período completo. A comparação com o rótulo original é descritiva, especialmente quando os valores foram alterados."
            )
        else:
            st.info("Modelo supervisionado indisponível. Execute o notebook 03 para publicá-lo.")
        if "tipo_carga_referencia" in output and output["tipo_carga_referencia"].notna().any():
            st.markdown("##### Tipos de carga de referência · período completo")
            load_counts = output["tipo_carga_referencia"].value_counts()
            load_columns = st.columns(3)
            for column, label in zip(load_columns, ("Light_Load", "Medium_Load", "Maximum_Load")):
                column.metric(label, int(load_counts.get(label, 0)))
            missing_load = int(output["tipo_carga_referencia"].isna().sum())
            if missing_load:
                st.caption(f"{missing_load} leituras sem tipo de carga de referência.")
            st.caption(
                "Contagens dos rótulos originais, não previsões do KNN. As alterações simuladas não recalculam esses rótulos."
            )
        else:
            st.caption(
                "A fonte selecionada não fornece tipos de carga de referência para comparação."
            )
        with st.container(border=True):
            st.markdown("#### Reprodução sincronizada")
            st.caption(
                "Os gráficos e a tabela acumulam as leituras até o instante selecionado. O traço pontilhado indica o limiar de anomalia."
            )
            _, chart_column, _ = st.columns([0.35, 11.3, 0.35])
            with chart_column:
                st.plotly_chart(
                    replay_figure(output, threshold, int(max_frames)), width="stretch", theme=None
                )
            st.caption(
                "Os clusters são uma projeção em duas variáveis; o modelo considera outras características. Os indicadores acima representam o período completo."
            )
        if "tipo_carga_referencia" in output and output["tipo_carga_referencia"].notna().any():
            st.caption(
                "O tipo de carga de referência está disponível no CSV para download; é um rótulo tarifário distinto do regime previsto."
            )
        st.download_button(
            "Baixar replay em CSV",
            output.to_csv(index=False).encode("utf-8-sig"),
            "replay_cenario.csv",
            "text/csv",
        )


def artifacts_view(audit: pd.DataFrame, versions: tuple[int, ...]) -> None:
    st.subheader("Origem e integridade")
    st.markdown(
        "Os artefatos registram os dados preparados, resultados, modelos e metadados "
        "gerados pelos notebooks. Eles permitem reproduzir a análise e verificar sua origem."
    )
    st.markdown(
        "**Base preparada:** leituras corrigidas e partições. **Resultados:** regimes e alertas "
        "históricos. **Modelos:** estimadores ajustados para aplicação em novas leituras. "
        "**Preparação e métricas:** configurações e avaliação. **Manifesto:** hashes de integridade."
    )
    st.caption(
        "SHA-256 comparado ao manifesto publicado. 'Não verificado' indica ausência de referência no manifesto."
    )
    themed_dataframe(audit, width="stretch", hide_index=True)
    status_warning(audit, "Preparação")
    if usable(audit, "Preparação"):
        try:
            meta = cached_preprocessing(versions[3])
            counts = meta.get("particoes", {}).get("linhas", {})
            st.markdown("#### Preparação · notebook 02")
            a, b, c = st.columns(3)
            a.metric("Treino", f"{counts.get('train', 0):,}")
            b.metric("Validação", f"{counts.get('validation', 0):,}")
            c.metric("Teste", f"{counts.get('test', 0):,}")
            with st.expander("Transformações e conjuntos de variáveis"):
                st.json(
                    {
                        "transformacoes": meta.get("transformacoes", {}),
                        "features": meta.get("conjuntos_de_features", {}),
                        "excluidas": meta.get("excluidas", {}),
                    }
                )
        except (OSError, ValueError, TypeError, KeyError) as error:
            st.error(f"Não foi possível ler os metadados do notebook 02: {error}")


def select_page(page_name: str, section_name: str | None = None) -> None:
    st.session_state["navigation_page"] = page_name
    if section_name is not None:
        st.session_state["navigation_section"] = section_name


st.sidebar.markdown("## ⚡ STEEL ENERGY")
st.sidebar.caption("ENERGIA · REGIMES · ANOMALIAS")
st.sidebar.divider()
page = st.session_state.get("navigation_page", "Apresentação do projeto")
section = st.session_state.get("navigation_section", "Dados e descobertas")
st.sidebar.markdown('<div class="nav-label">NAVEGAÇÃO</div>', unsafe_allow_html=True)
st.sidebar.button(
    "📋  Apresentação do projeto",
    key="nav_project",
    width="stretch",
    type="primary" if page == "Apresentação do projeto" else "tertiary",
    on_click=select_page,
    args=("Apresentação do projeto",),
)
with st.sidebar.expander("📊  Visão geral", expanded=page == "Visão geral"):
    for label in (
        "Dados e descobertas",
        "Modelos e avaliação",
        "Consumo e regimes",
        "Leituras e alertas",
    ):
        st.button(
            label,
            key=f"nav_{label}",
            width="stretch",
            type="primary" if page == "Visão geral" and section == label else "tertiary",
            on_click=select_page,
            args=("Visão geral", label),
        )
for label, icon in (("Cenários", "🧪"), ("Artefatos", "📁")):
    st.sidebar.button(
        f"{icon}  {label}",
        key=f"nav_{label}",
        width="stretch",
        type="primary" if page == label else "tertiary",
        on_click=select_page,
        args=(label,),
    )
st.sidebar.divider()
versions = artifact_versions()
audit = cached_audit(versions)
st.markdown(
    '<h1>Regimes e anomalias no <span style="color: #C4A35A;">consumo</span></h1>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="subtitle">Explore padrões de consumo, identifique leituras incomuns e simule cenários.</div>',
    unsafe_allow_html=True,
)
st.caption("Estudo acadêmico · análise histórica")
if page == "Apresentação do projeto":
    project_view()
elif page == "Visão geral":
    status_warning(audit, "Métricas")
    try:
        metrics = cached_metrics(versions[1]) if usable(audit, "Métricas") else {}
    except (OSError, ValueError, TypeError):
        metrics = {}
    frame = pd.DataFrame()
    if section in ("Consumo e regimes", "Leituras e alertas"):
        status_warning(audit, "Resultados")
        try:
            frame = cached_results(versions[0]) if usable(audit, "Resultados") else pd.DataFrame()
            frame = period_filter(frame)
        except (OSError, ValueError, KeyError) as error:
            st.error(f"Não foi possível ler os resultados do notebook 03: {error}")
    general_view(frame, metrics, section)
elif page == "Cenários":
    scenario_view(audit, versions)
else:
    artifacts_view(audit, versions)

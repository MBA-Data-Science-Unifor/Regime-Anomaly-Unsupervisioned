"""Dashboard histórico: consumo, regimes, anomalias e cenários controlados."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import joblib
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from regime_anomaly import preprocessing as pp
from regime_anomaly.artifacts import ArtifactStore
from regime_anomaly.dashboard import (
    PREPARED_PATH,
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

st.markdown(
    """<style>
    .stApp {background: #101820; color: #e7eeed;}
    [data-testid="stSidebar"] {background: #131e26; border-right: 1px solid #283941;}
    [data-testid="stMainBlockContainer"] {padding-top: 2.5rem; max-width: 1500px;}
    div[data-testid="stMetric"] {background: #16242b; border: 1px solid #293b40;
        border-radius: 10px; padding: 18px 20px; min-height: 105px;}
    div[data-testid="stMetricLabel"] {color: #a8bbb9;}
    div[data-testid="stMetricValue"] {color: #f0f6f4; font-weight: 600;}
    div[data-testid="stVerticalBlockBorderWrapper"] > div {background: #142128;
        border: 1px solid #293b40; border-radius: 10px;}
    .stTabs [data-baseweb="tab-list"] {gap: 8px; border-bottom: 1px solid #293b40;}
    .stTabs [data-baseweb="tab"] {padding: 12px 14px; color: #a8bbb9;}
    .stTabs [aria-selected="true"] {color: #7bd3bd;}
    .eyebrow {font-size: .72rem; color: #7bd3bd; letter-spacing: .12em; font-weight: 600;}
    .subtitle {color: #a8bbb9; margin-top: -.45rem;}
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
        font_color="#cbd5ea",
        margin={"l": 12, "r": 12, "t": 30, "b": 10},
        legend_title_text="",
        colorway=["#59d8c3", "#8c9aff", "#ffad74", "#f37284"],
    )
    fig.update_xaxes(gridcolor="#293b40")
    fig.update_yaxes(gridcolor="#293b40")
    return fig


def replay_figure(output: pd.DataFrame, threshold: float, max_frames: int) -> go.Figure:
    """Build one synchronized animation for all replay views."""
    positions = list(range(0, len(output), max(1, -(-len(output) // max_frames))))
    if positions[-1] != len(output) - 1:
        positions.append(len(output) - 1)
    regimes = sorted(output["regime_simulado"].dropna().unique())
    colors = ["#59d8c3", "#8c9aff", "#ffad74", "#f37284"]
    has_load = "tipo_carga_referencia" in output and output["tipo_carga_referencia"].notna().any()
    group_columns = (["tipo_carga_referencia"] if has_load else []) + (["tipo_carga_previsto"] if "tipo_carga_previsto" in output else []) + ["regime_simulado"]
    table_rows = len(output.groupby(group_columns, dropna=False))
    table_height = max(180, 55 + 28 * table_rows)
    chart_height = 850
    figure_height = chart_height + table_height + 180
    fig = make_subplots(rows=3, cols=2, specs=[[{"colspan": 2}, None], [{}, {}], [{"colspan": 2, "type": "table"}, None]],
                        subplot_titles=("Consumo ao longo do tempo", "Escore de anomalia", "Regimes previstos", "Resumo por regime"),
                        vertical_spacing=0.06, row_heights=[425, 425, table_height])
    fig.add_trace(go.Scatter(name="Referência", line={"color": "#81949a", "width": 1}), row=1, col=1)
    fig.add_trace(go.Scatter(name="Simulado", line={"color": "#59d8c3", "width": 2}), row=1, col=1)
    fig.add_trace(go.Scatter(name="Anomalia filtrada", mode="markers", marker={"color": "#ff7485", "size": 9, "symbol": "x"}), row=1, col=1)
    fig.add_trace(go.Scatter(name="Escore de referência", line={"color": "#81949a"}), row=2, col=1)
    fig.add_trace(go.Scatter(name="Escore simulado", line={"color": "#59d8c3"}), row=2, col=1)
    for index, regime in enumerate(regimes):
        fig.add_trace(go.Scatter(name=str(regime), mode="markers", marker={"color": colors[index % len(colors)], "size": 6, "opacity": 0.7}), row=2, col=2)
    fig.add_trace(go.Scatter(name="Anomalia no cluster", mode="markers", marker={"color": "#ff7485", "size": 9, "symbol": "x"}), row=2, col=2)
    headings = (["Tipo de carga (referência)"] if has_load else []) + (["Tipo de carga (KNN)"] if "tipo_carga_previsto" in output else []) + ["Regime previsto", "Leituras", "Anomalias filtradas"]
    fig.add_trace(go.Table(header={"values": headings, "height": 32, "fill_color": "#293b40", "font": {"color": "white"}}, cells={"values": [[] for _ in headings], "height": 28, "fill_color": "#16242b", "font": {"color": "white"}}), row=3, col=1)
    fig.add_shape(type="line", xref="x2 domain", yref="y2", x0=0, x1=1,
                  y0=threshold, y1=threshold, line={"dash": "dash", "color": "#ffcb70"})

    def frame_data(position):
        part = output.iloc[:position + 1]
        anomalies = part.loc[part["alerta_filtrado"]]
        data = [go.Scatter(x=part["timestamp"], y=part["consumo_base_kwh"]),
                go.Scatter(x=part["timestamp"], y=part["consumo_simulado_kwh"]),
                go.Scatter(x=anomalies["timestamp"], y=anomalies["consumo_simulado_kwh"]),
                go.Scatter(x=part["timestamp"], y=part["escore_base"]),
                go.Scatter(x=part["timestamp"], y=part["escore_simulado"])]
        for regime in regimes:
            group = part.loc[part["regime_simulado"] == regime]
            data.append(go.Scatter(x=group["consumo_simulado_kwh"], y=group["reativa_adiantada_simulada_kvarh"], text=group["timestamp"].astype(str)))
        data.append(go.Scatter(x=anomalies["consumo_simulado_kwh"], y=anomalies["reativa_adiantada_simulada_kvarh"]))
        counts = part.groupby(group_columns, dropna=False).agg(leituras=("timestamp", "size"), anomalias=("alerta_filtrado", "sum")).reset_index().fillna("Sem referência")
        data.append(go.Table(cells={"values": [counts[column].tolist() for column in group_columns + ["leituras", "anomalias"]]}))
        return data

    initial = frame_data(positions[0])
    for trace, values in zip(fig.data, initial):
        trace.update(values)
    fig.frames = [go.Frame(name=str(position), data=frame_data(position), traces=list(range(len(fig.data)))) for position in positions]
    def bounds(values):
        low, high = float(values.min()), float(values.max())
        padding = (high - low) * 0.05 if high > low else max(abs(high) * 0.05, 0.1)
        return [low - padding, high + padding]

    time_start, time_end = output["timestamp"].min(), output["timestamp"].max()
    time_padding = (time_end - time_start) * 0.02 if time_end > time_start else pd.Timedelta(minutes=15)
    time_range = [time_start - time_padding, time_end + time_padding]
    consumption_range = bounds(pd.concat([output["consumo_base_kwh"], output["consumo_simulado_kwh"]]))
    score_range = bounds(pd.concat([output["escore_base"], output["escore_simulado"], pd.Series([threshold])]))
    fig.update_xaxes(title_text="Data e hora", range=time_range, row=1, col=1)
    fig.update_yaxes(title_text="Consumo (kWh)", range=consumption_range, row=1, col=1)
    fig.update_xaxes(title_text="Data e hora", range=time_range, row=2, col=1)
    fig.update_yaxes(title_text="Escore", range=score_range, row=2, col=1)
    fig.update_xaxes(title_text="Consumo (kWh)", range=bounds(output["consumo_simulado_kwh"]), row=2, col=2)
    fig.update_yaxes(title_text="Reativa adiantada (kvarh)", range=bounds(output["reativa_adiantada_simulada_kvarh"]), row=2, col=2)
    fig.update_layout(height=figure_height, hovermode="closest", legend={"orientation": "h", "y": 1.08},
        updatemenus=[{"type": "buttons", "direction": "left", "x": 0, "y": 1.14, "buttons": [
            {"label": "▶ Reproduzir", "method": "animate", "args": [None, {"mode": "immediate", "frame": {"duration": 150, "redraw": True}, "fromcurrent": False, "transition": {"duration": 0}}]},
            {"label": "❚❚ Pausar", "method": "animate", "args": [[None], {"mode": "immediate", "frame": {"duration": 0, "redraw": True}, "transition": {"duration": 0}}]}]}],
        sliders=[{"currentvalue": {"prefix": "Até: "}, "steps": [{"label": output.iloc[pos]["timestamp"].strftime("%d/%m %H:%M"), "method": "animate", "args": [[str(pos)], {"mode": "immediate", "frame": {"duration": 0, "redraw": True}, "transition": {"duration": 0}}]} for pos in positions]}])
    plot_style(fig)
    fig.update_layout(margin={"l": 20, "r": 20, "t": 100, "b": 100})
    return fig


def period_filter(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or "timestamp" not in frame:
        return frame
    first, last = frame["timestamp"].min(), frame["timestamp"].max()
    picked = st.sidebar.date_input(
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
        "Alertas filtrados", f"{alert_count:,}".replace(",", ".") if classified_count else "—"
    )
    cards[2].metric(
        "Taxa de alertas",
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
        st.caption("Média diária das leituras de 15 minutos · dados históricos")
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
            daily_counts = daily_alert_counts(frame)
            daily = daily.merge(daily_counts, on="timestamp", how="left")
            highlighted = daily[(daily["Mantidos"] > 0) | (daily["Suprimidos"] > 0)]
            if not highlighted.empty:
                fig.add_scatter(
                    x=highlighted["timestamp"],
                    y=highlighted["energy_consumption_kwh"],
                    mode="markers",
                    name="Dia com alertas brutos",
                    customdata=highlighted[["Mantidos", "Suprimidos"]].to_numpy(),
                    hovertemplate="Data: %{x|%d/%m/%Y}<br>Média diária: %{y:.2f} kWh<br>Mantidos: %{customdata[0]}<br>Suprimidos: %{customdata[1]}<extra></extra>",
                    marker={
                        "color": "#ff677d",
                        "size": 10,
                        "symbol": "diamond",
                        "line": {"color": "white", "width": 1.5},
                    },
                )
            st.plotly_chart(plot_style(fig), width="stretch")
            st.caption(
                "Losangos indicam dias com alertas brutos; a posição vertical é a média diária, não a leitura individual."
            )
    with right, st.container(border=True):
        st.subheader("Composição dos regimes")
        st.caption("Distribuição das leituras no período")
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
                color_discrete_sequence=["#59d8c3", "#8c9aff", "#ffad74"],
            )
            st.plotly_chart(plot_style(fig), width="stretch")
        else:
            st.info("Os resultados não incluem nomes de regimes.")
    st.caption("Alertas indicam leituras incomuns para investigação; não são falhas confirmadas.")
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
        help="A janela inicial mostra os últimos sete dias do período selecionado na barra lateral.",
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
            line={"color": "rgba(127, 164, 196, 0.35)", "width": 1},
            visible=not only_alerts,
            name="Média horária" if long_window else "Leituras",
        )
        for name, mask, color, symbol in (
            ("Mantidos", kept, "#ff657c", "triangle-up"),
            ("Suprimidos", suppressed, "#ffcb70", "circle"),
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
                    "line": {"color": "#11142d", "width": 2},
                },
                hovertemplate=f"{name}<br>Data: %{{x|%d/%m/%Y %H:%M}}<br>{label}: %{{y:.3f}}<extra></extra>",
            )
        st.plotly_chart(plot_style(fig), width="stretch")
        st.caption(
            "Triângulo vermelho: alerta mantido. Círculo amarelo: alerta bruto suprimido pelo filtro. "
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
    st.dataframe(data.tail(100), width="stretch", hide_index=True)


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
            color_discrete_map={"Mantidos": "#ff657c", "Suprimidos": "#ffcb70"},
            labels={"timestamp": "Data"},
        )
        st.plotly_chart(plot_style(fig), width="stretch")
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
    st.dataframe(selected, width="stretch", hide_index=True)
    st.download_button(
        "Baixar seleção em CSV",
        selected.to_csv(index=False).encode("utf-8-sig"),
        "alertas.csv",
        "text/csv",
    )


def models_view(metrics: dict) -> None:
    st.subheader("Modelos e avaliação")
    st.caption("Cada modelo responde a uma pergunta diferente. O tipo de carga exibido nas tabelas é um rótulo da fonte, não uma previsão do K-Means.")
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
            "O teste é retrospectivo: a EDA já examinou o ano inteiro. Não há rótulos de falha para medir a precisão do Isolation Forest."
        )
    with st.expander("Métricas publicadas pelo notebook 03"):
        st.json(metrics or {})


def scenario_view(audit: pd.DataFrame, versions: tuple[int, ...]) -> None:
    st.subheader("Laboratório de cenários")
    st.caption("Defina um período, gere ou carregue as leituras e observe a resposta dos modelos ao longo do tempo.")
    with st.container(border=True):
        st.markdown("#### Modelos e categorias na simulação")
        st.dataframe(pd.DataFrame([
            {"Modelo ou referência": "K-Means · não supervisionado", "Papel": "Prevê o regime elétrico de cada leitura.", "Categorias ou saída": "ocioso indutivo · ocioso capacitivo · produção", "Uso no replay": "Aplicado à série simulada"},
            {"Modelo ou referência": "Isolation Forest · não supervisionado", "Papel": "Calcula o escore de atipicidade; o limiar e o filtro determinam os alertas.", "Categorias ou saída": "sem alerta · alerta bruto · alerta filtrado", "Uso no replay": "Aplicado à série simulada"},
            {"Modelo ou referência": "KNN · supervisionado", "Papel": "Classifica o tipo de carga a partir das leituras.", "Categorias ou saída": "Light_Load · Medium_Load · Maximum_Load", "Uso no replay": "Aplicado quando o artefato está disponível"},
            {"Modelo ou referência": "Load_Type · referência", "Papel": "Rótulo original da fonte, quando disponível.", "Categorias ou saída": "Light_Load · Medium_Load · Maximum_Load", "Uso no replay": "Exibido para comparação quando presente"},
        ]), hide_index=True, width="stretch")
        st.caption("Regimes e tipos de carga descrevem aspectos diferentes e não têm correspondência fixa. Alertas indicam leituras atípicas, não falhas confirmadas.")
    with st.expander("Dicionário de rótulos e alertas"):
        st.markdown("**Tipos de carga (`Load_Type`) — referência da base**")
        st.dataframe(pd.DataFrame([
            {"Rótulo": "Light_Load", "Significado": "Categoria de carga leve da base, associada a faixas horárias de menor carga."},
            {"Rótulo": "Medium_Load", "Significado": "Categoria de carga média da base."},
            {"Rótulo": "Maximum_Load", "Significado": "Categoria de carga máxima da base."},
        ]), hide_index=True, width="stretch")
        st.caption("Essas categorias são rótulos de referência e apresentam forte relação com o calendário tarifário. Não são previsões de falha nem equivalem diretamente aos clusters.")
        st.markdown("**Regimes descobertos — perfis elétricos do K-Means**")
        st.dataframe(pd.DataFrame([
            {"Rótulo": "ocioso indutivo", "Significado": "Perfil de baixo consumo com características indutivas; associado a períodos longos de baixa atividade."},
            {"Rótulo": "ocioso capacitivo", "Significado": "Perfil de baixo consumo com características capacitivas; observado também em pausas entre blocos de produção."},
            {"Rótulo": "produção", "Significado": "Perfil de maior consumo elétrico, interpretado como atividade produtiva."},
        ]), hide_index=True, width="stretch")
        st.caption("Os nomes são interpretações dos perfis e ainda precisam de validação pela operação. Não existe uma correspondência fixa entre cada regime e um tipo de carga. O Load_Type não é entrada do modelo de regimes.")
        st.caption("No replay: o K-Means prevê o regime, o Isolation Forest calcula alertas e o KNN prevê o tipo de carga quando seu artefato está disponível.")
        st.markdown("**Alertas**")
        st.markdown("**Bruto:** leitura sinalizada como atípica pelo modelo. **Filtrado:** alerta bruto mantido após a supressão de leituras na fronteira entre regimes. Uma anomalia não é uma falha confirmada.")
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
            try:
                synthetic_seed = st.number_input("Semente aleatória", min_value=0, value=42, step=1)
                timeline_frame = generate_synthetic_generalization_frame(
                    prepared, start=generated_period[0], end=generated_period[1], seed=synthetic_seed
                )
                timeline_days = sorted(timeline_frame[pp.TIMESTAMP_COLUMN].dt.date.unique())
                validation_only = False
                st.caption("Série sintética: útil para teste de sensibilidade e calendário; não substitui dados reais de outro ano.")
            except (ValueError, KeyError, TypeError) as error:
                st.error(f"Não foi possível gerar a série sintética: {error}")
                return
        if source_choice.startswith("CSV"):
            upload = st.file_uploader(
                "CSV histórico de outro ano", type="csv",
                key="generalization_csv",
                help="Envie o layout UCI original ou colunas snake_case. O arquivo deve ter leituras consecutivas de 15 minutos e não é usado para retreinar o modelo.",
            )
            if upload is None:
                st.info("Envie um CSV de outro ano para avaliar a generalização do modelo congelado.")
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
            if source_choice.startswith("Gerar"):
                period = generated_period
                st.caption(f"Período do replay: {period[0]:%d/%m/%Y} a {period[1]:%d/%m/%Y}")
            else:
                period = st.date_input(
                    "Período do replay", value=(timeline_days[0], initial_end), min_value=timeline_days[0], max_value=timeline_days[-1],
                    key=f"timeline_period_{source_choice}_{timeline_days[0]}_{timeline_days[-1]}",
                    help="O período deve estar dentro das datas disponíveis na fonte selecionada."
                )
            a, b, c = st.columns(3)
            usage_change = a.number_input("Variação no consumo (%)", value=20.0, step=5.0)
            reactive_change = b.number_input("Variação na reativa adiantada (%)", value=0.0, step=5.0)
            factor_change = c.number_input("Variação no fator atrasado (%)", value=0.0, step=5.0)
            max_frames = st.select_slider(
                "Resolução da animação", options=[48, 96, 192, 384], value=96,
                help="Mais quadros preservam mais leituras, mas tornam o replay mais lento.",
            )
            run_timeline = st.form_submit_button("Executar replay", type="primary")
        if run_timeline:
            if not isinstance(period, tuple) or len(period) != 2:
                st.info("Selecione a data inicial e final do replay.")
            else:
                try:
                    bundle = ArtifactStore().model()
                    supervised_path = PREPARED_PATH.parent.parent.parent / "models" / "supervised_load_type.joblib"
                    supervised_model = joblib.load(supervised_path) if usable(audit, "Modelo supervisionado") and supervised_path.exists() else None
                    output = timeline_scenario(
                        bundle,
                        timeline_frame,
                        start=period[0], end=period[1],
                        variations={
                            pp.USAGE: usage_change,
                            pp.LEADING_KVARH: reactive_change,
                            pp.LAGGING_PF: factor_change,
                        },
                        validation_only=validation_only,
                        supervised_model=supervised_model,
                    )
                    st.session_state["timeline_scenario_results"] = (
                        output, bundle.anomaly_threshold, max_frames, source_choice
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
            st.caption("Previsões para as leituras simuladas, no período completo. A comparação com o rótulo original é descritiva, especialmente quando os valores foram alterados.")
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
            st.caption("Contagens dos rótulos originais, não previsões do KNN. As alterações simuladas não recalculam esses rótulos.")
        else:
            st.caption("A fonte selecionada não fornece tipos de carga de referência para comparação.")
        with st.container(border=True):
            st.markdown("#### Reprodução sincronizada")
            st.caption("Os gráficos e a tabela acumulam as leituras até o instante selecionado. O traço pontilhado indica o limiar de anomalia.")
            st.plotly_chart(replay_figure(output, threshold, int(max_frames)), width="stretch")
            st.caption("Os clusters são uma projeção em duas variáveis; o modelo considera outras características. Os indicadores acima representam o período completo.")
        if "tipo_carga_referencia" in output and output["tipo_carga_referencia"].notna().any():
            st.caption("O tipo de carga de referência está disponível no CSV para download; é um rótulo tarifário distinto do regime previsto.")
        st.download_button("Baixar replay em CSV", output.to_csv(index=False).encode("utf-8-sig"), "replay_cenario.csv", "text/csv")


def artifacts_view(audit: pd.DataFrame, versions: tuple[int, ...]) -> None:
    st.subheader("Origem e integridade")
    st.caption(
        "SHA-256 comparado ao manifesto publicado. 'Não verificado' indica ausência de referência no manifesto."
    )
    st.dataframe(audit, width="stretch", hide_index=True)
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
    st.markdown("#### Aplicar modelo publicado a um CSV")
    st.caption(
        "Use as colunas da base UCI; `Load_Type`, se presente, é ignorado. O modelo não é reajustado."
    )
    status_warning(audit, "Modelo")
    upload = st.file_uploader("Arquivo CSV", type="csv", disabled=not usable(audit, "Modelo"))
    if upload is not None:
        try:
            prediction = ArtifactStore().model().predict(pd.read_csv(upload))
            st.dataframe(prediction, width="stretch", hide_index=True)
        except (OSError, ValueError, KeyError, TypeError, NotImplementedError) as error:
            st.error(f"Não foi possível aplicar o modelo: {error}")


st.sidebar.markdown("## ⚡ STEEL ENERGY")
st.sidebar.caption("ENERGIA · REGIMES · ANOMALIAS")
st.sidebar.divider()
st.sidebar.caption("Análise de dados históricos")
versions = artifact_versions()
audit = cached_audit(versions)
st.markdown('<div class="eyebrow">STEEL ENERGY / ANÁLISE OPERACIONAL</div>', unsafe_allow_html=True)
st.title("Regimes e anomalias no consumo")
st.markdown(
    '<div class="subtitle">Explore padrões de consumo, identifique leituras incomuns e simule cenários.</div>',
    unsafe_allow_html=True,
)
st.caption("Base histórica de 2018 · demonstração, não telemetria ao vivo")
status_warning(audit, "Resultados")
try:
    frame = cached_results(versions[0]) if usable(audit, "Resultados") else pd.DataFrame()
    frame = period_filter(frame)
except (OSError, ValueError, KeyError) as error:
    st.error(f"Não foi possível ler os resultados do notebook 03: {error}")
    frame = pd.DataFrame()
try:
    metrics = cached_metrics(versions[1]) if usable(audit, "Métricas") else {}
except (OSError, ValueError, TypeError):
    metrics = {}
tabs = st.tabs(["Visão geral", "Monitoramento", "Alertas", "Modelos", "Cenários", "Artefatos"])
with tabs[0]:
    overview(frame)
with tabs[1]:
    monitoring(frame)
with tabs[2]:
    alerts_view(frame)
with tabs[3]:
    status_warning(audit, "Métricas")
    models_view(metrics)
with tabs[4]:
    scenario_view(audit, versions)
with tabs[5]:
    artifacts_view(audit, versions)

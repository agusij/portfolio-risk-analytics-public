"""Stress Scenarios: historical outcomes of continuous portfolio simulations."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.theme import show_plotly_chart
from dashboard.data import (
    ASSET_COLORS,
    BENCHMARK_PORTFOLIO,
    SCHEDULES,
    compare_allocations,
    simulate_allocation,
)
from dashboard.views.risk import risk_timeseries
from src.portfolio import portfolio_allocations
from src.risk_metrics import drawdown_series


STRESS_WINDOWS = {
    "COVID selloff": ("2020-02-20", "2020-03-23"),
    "2022 calendar year": ("2022-01-03", "2022-12-30"),
    "April 2025 tariff shock and rebound": ("2025-04-03", "2025-04-09"),
}
MIN_CORRELATION_SESSIONS = 20
SELECTED_COLOR = "#2498B8"
COMPARISON_COLOR = "#74879C"


def stress_comparison(portfolio_returns: pd.DataFrame) -> pd.DataFrame:
    """Summarize complete fixed windows using continuous portfolio return histories."""
    rows = []
    for window, (start, end) in STRESS_WINDOWS.items():
        sample = portfolio_returns.loc[start:end]
        if (
            len(sample) < 2
            or sample.index[0] != pd.Timestamp(start)
            or sample.index[-1] != pd.Timestamp(end)
        ):
            continue
        cumulative = (1 + sample).prod() - 1
        drawdowns = sample.apply(drawdown_series).min()
        for name in sample.columns:
            rows.append({
                "Scenario": window,
                "Portfolio": name,
                "Sessions": len(sample),
                "Return": cumulative[name],
                "Drawdown": drawdowns[name],
            })
    return pd.DataFrame(rows)


def comparison_bar(table: pd.DataFrame, field: str, selected: str) -> go.Figure:
    """Display outcomes on a common signed axis with the active portfolio highlighted."""
    figure = go.Figure(go.Bar(
        x=table[field],
        y=table["Portfolio"],
        orientation="h",
        marker_color=[
            SELECTED_COLOR if name == selected else COMPARISON_COLOR
            for name in table["Portfolio"]
        ],
        text=[f"{value:+.1%}" for value in table[field]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>%{x:.2%}<extra></extra>",
    ))
    low = min(0.0, table[field].min())
    high = max(0.0, table[field].max())
    padding = max((high - low) * 0.18, 0.02)
    figure.update_layout(
        height=300,
        margin={"l": 8, "r": 30, "t": 8, "b": 12},
        xaxis={
            "title": field, "tickformat": ".0%",
            "range": [low - padding, high + padding], "zeroline": True,
        },
        yaxis={"autorange": "reversed", "title": None},
        showlegend=False,
    )
    return figure


def render_stress(
    daily_returns: pd.DataFrame,
    price_dates: pd.DatetimeIndex,
    portfolio: str,
    rebalance: str,
    cost_bps: float,
) -> None:
    """Compare selected portfolios within previously defined market stress windows."""
    _, portfolio_returns, _ = compare_allocations(daily_returns, rebalance, cost_bps)
    comparisons = stress_comparison(portfolio_returns)
    if comparisons.empty:
        st.info("No complete historical stress windows are available in this snapshot.")
        return

    windows = list(comparisons["Scenario"].unique())
    remembered = st.session_state.get("stress_window", windows[0])
    default = windows.index(remembered) if remembered in windows else 0
    title, window_column = st.columns([3, 1.4], vertical_alignment="center")
    with title:
        st.subheader("Stress scenarios")
        st.caption("Fixed historical event windows · continuous full-history portfolio weights")
    window = window_column.selectbox(
        "Historical window",
        windows,
        index=default,
        key="stress_window_widget",
        on_change=lambda: st.session_state.update(stress_window=st.session_state["stress_window_widget"]),
    )
    start, end = STRESS_WINDOWS[window]
    window_table = comparisons.loc[comparisons["Scenario"].eq(window)].set_index("Portfolio")
    selected = window_table.loc[portfolio]
    benchmark = window_table.loc[BENCHMARK_PORTFOLIO]
    relative_return = (selected["Return"] - benchmark["Return"]) * 100

    metrics = st.columns(4)
    with metrics[0].container(border=True):
        st.metric("Portfolio return", f"{selected['Return']:+.1%}")
        st.caption(f"{pd.Timestamp(start):%d %b %Y} – {pd.Timestamp(end):%d %b %Y}")
    with metrics[1].container(border=True):
        st.metric("SPY return", f"{benchmark['Return']:+.1%}")
        st.caption("Same historical window")
    with metrics[2].container(border=True):
        st.metric("Relative return", f"{relative_return:+.1f} pp")
        st.caption("Portfolio minus SPY")
    with metrics[3].container(border=True):
        st.metric("Maximum drawdown", f"{selected['Drawdown']:.1%}")
        st.caption(f"{int(selected['Sessions'])} trading sessions")

    return_column, drawdown_column = st.columns(2, gap="medium")
    with return_column.container(border=True):
        st.markdown("**Stress-window return comparison**")
        st.caption(f"Cumulative net returns · {SCHEDULES[rebalance]} rebalancing")
        show_plotly_chart(
            comparison_bar(window_table.reset_index(), "Return", portfolio),
            width="stretch", key="stress_return_comparison", config={"displaylogo": False},
        )
    with drawdown_column.container(border=True):
        st.markdown("**Worst drawdowns by allocation**")
        st.caption("Largest peak-to-trough loss within this window, including initial wealth.")
        show_plotly_chart(
            comparison_bar(window_table.reset_index(), "Drawdown", portfolio),
            width="stretch", key="stress_drawdown_comparison", config={"displaylogo": False},
        )

    sample = portfolio_returns.loc[start:end]
    event_start_position = price_dates.get_loc(sample.index[0])
    previous_date = price_dates[event_start_position - 1]
    initial = pd.DataFrame(0.0, index=pd.DatetimeIndex([previous_date]), columns=sample.columns)
    event_growth = pd.concat([initial, (1 + sample).cumprod() - 1])
    event_drawdown = pd.concat([initial, sample.apply(drawdown_series)])

    growth_column, path_column = st.columns(2, gap="medium")
    with growth_column.container(border=True):
        st.markdown("**Performance during the window**")
        st.caption("Cumulative return from the closing value before the first event session.")
        figure = risk_timeseries(event_growth, portfolio, "Cumulative return")
        figure.add_hline(y=0, line_dash="dot", line_color=COMPARISON_COLOR, opacity=0.6)
        show_plotly_chart(figure, width="stretch", key="stress_performance", config={"displaylogo": False})
    with path_column.container(border=True):
        st.markdown("**Drawdown during the window**")
        st.caption("Daily peak-to-trough loss for the portfolio and SPY.")
        figure = risk_timeseries(event_drawdown, portfolio, "Drawdown")
        figure.add_hline(y=0, line_dash="dot", line_color=COMPARISON_COLOR, opacity=0.6)
        show_plotly_chart(figure, width="stretch", key="stress_drawdown", config={"displaylogo": False})

    asset_sample = daily_returns.loc[start:end]
    asset_performance = (1 + asset_sample).prod() - 1
    _, weights = simulate_allocation(daily_returns, portfolio, rebalance, cost_bps)
    target = portfolio_allocations(daily_returns.columns)[portfolio]
    # The initial exposure reflects drift from the preceding trading session.
    pre_window = weights.loc[previous_date] if previous_date in weights.index else target
    ending = weights.loc[sample.index[-1]]
    exposure = pd.DataFrame({
        "ETF": asset_performance.index,
        "Asset return": asset_performance.to_numpy(),
        "Pre-window weight": pre_window.reindex(asset_performance.index).to_numpy(),
        "Ending weight": ending.reindex(asset_performance.index).to_numpy(),
    })

    asset_column, exposure_column = st.columns([1.3, 1], gap="medium")
    with asset_column.container(border=True):
        st.markdown("**Asset behavior during the event**")
        st.caption("Individual ETF cumulative adjusted returns.")
        figure = go.Figure(go.Bar(
            x=asset_performance.values, y=asset_performance.index, orientation="h",
            marker_color=[ASSET_COLORS[ticker] for ticker in asset_performance.index],
            text=[f"{value:+.1%}" for value in asset_performance],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:.2%}<extra></extra>",
        ))
        low = min(0.0, asset_performance.min())
        high = max(0.0, asset_performance.max())
        padding = max((high - low) * 0.18, 0.02)
        figure.update_layout(
            height=330,
            margin={"l": 8, "r": 30, "t": 8, "b": 12},
            xaxis={"tickformat": ".0%", "range": [low - padding, high + padding]},
            yaxis={"autorange": "reversed"},
            showlegend=False,
        )
        show_plotly_chart(figure, width="stretch", key="stress_assets", config={"displaylogo": False})
    with exposure_column.container(border=True):
        st.markdown("**Diversification in the selected portfolio**")
        st.caption("Exposure immediately before the window and at its final close.")
        st.dataframe(
            exposure, hide_index=True, width="stretch", key="stress_asset_weights",
            column_config={
                "Asset return": st.column_config.NumberColumn(format="percent"),
                "Pre-window weight": st.column_config.NumberColumn(format="percent"),
                "Ending weight": st.column_config.NumberColumn(format="percent"),
            },
        )
        if len(asset_sample) >= MIN_CORRELATION_SESSIONS:
            correlation = asset_sample.corr()
            pairs = st.columns(2)
            for column, ticker in zip(pairs, ("TLT", "GLD")):
                value = correlation.loc["SPY", ticker]
                column.metric(f"SPY / {ticker} correlation", f"{value:.2f}" if np.isfinite(value) else "N/A")
            st.caption("Pearson correlation within the selected event.")
        else:
            st.caption(
                f"Within-window correlations require at least {MIN_CORRELATION_SESSIONS} observations "
                f"under the exploratory convention. This event contains {len(asset_sample)}."
            )

    with st.container(border=True):
        st.markdown("**All historical scenarios**")
        st.caption(f"{portfolio} versus SPY · continuous simulation with the selected schedule and costs.")
        portfolio_rows = comparisons.loc[comparisons["Portfolio"].eq(portfolio)].set_index("Scenario")
        benchmark_rows = comparisons.loc[comparisons["Portfolio"].eq(BENCHMARK_PORTFOLIO)].set_index("Scenario")
        all_windows = portfolio_rows[["Sessions", "Return", "Drawdown"]].rename(columns={
            "Return": "Portfolio return", "Drawdown": "Portfolio drawdown",
        })
        all_windows["SPY return"] = benchmark_rows["Return"]
        all_windows["Relative return (pp)"] = (all_windows["Portfolio return"] - all_windows["SPY return"]) * 100
        st.dataframe(
            all_windows.reset_index()[[
                "Scenario", "Sessions", "Portfolio return", "SPY return",
                "Relative return (pp)", "Portfolio drawdown",
            ]],
            hide_index=True, width="stretch", key="stress_all_windows",
            column_config={
                "Scenario": st.column_config.TextColumn(width="large"),
                "Sessions": st.column_config.NumberColumn(format="%d"),
                "Portfolio return": st.column_config.NumberColumn(format="percent"),
                "SPY return": st.column_config.NumberColumn(format="percent"),
                "Relative return (pp)": st.column_config.NumberColumn(format="%+.2f"),
                "Portfolio drawdown": st.column_config.NumberColumn(format="percent"),
            },
        )
    st.caption(
        "Retrospective historical windows · Returns reflect continuous full-history simulations · "
        "Initial window wealth includes the preceding session's close"
    )

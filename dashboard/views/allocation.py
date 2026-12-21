"""Allocation Lab: portfolio weight drift, rebalancing and trading expenses."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.theme import show_plotly_chart
from dashboard.data import ASSET_COLORS, SCHEDULES, simulate_allocation
from src.portfolio import portfolio_allocations


SELECTED_COLOR = "#2498B8"
COMPARISON_COLOR = "#74879C"


def weight_drift_chart(weights: pd.DataFrame) -> go.Figure:
    """Plot all invested assets as a stacked end-of-session weight history."""
    figure = go.Figure()
    for ticker in weights.columns:
        if weights[ticker].eq(0).all():
            continue
        figure.add_scatter(
            x=weights.index,
            y=weights[ticker],
            name=ticker,
            mode="lines",
            line={"color": ASSET_COLORS[ticker], "width": 0.6},
            fillcolor=ASSET_COLORS[ticker],
            stackgroup="weights",
            hovertemplate="%{x|%d %b %Y}<br>%{y:.2%}<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(
        height=330,
        margin={"l": 8, "r": 12, "t": 8, "b": 12},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08},
        yaxis={"title": "Allocation weight", "tickformat": ".0%", "range": [0, 1]},
        xaxis={"title": None},
    )
    return figure


def schedule_comparison(
    daily_returns: pd.DataFrame, portfolio: str, cost_bps: float
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare the same target allocation under all five schedules and both costs."""
    rows = []
    sensitivity = []
    for schedule, label in SCHEDULES.items():
        no_cost, _ = simulate_allocation(daily_returns, portfolio, schedule, 0)
        charged, _ = simulate_allocation(daily_returns, portfolio, schedule, 10)
        result, _ = simulate_allocation(daily_returns, portfolio, schedule, cost_bps)
        rows.append({
            "Schedule": label,
            "End value": result["wealth"].iloc[-1],
            "Turnover": result["turnover"].sum(),
            "Trade days": int(result["turnover"].gt(1e-12).sum()),
            "Trading expenses": result["transaction_cost"].sum(),
        })
        sensitivity.append({
            "Schedule": label,
            "Zero-cost end value": no_cost["wealth"].iloc[-1],
            "10 bps end value": charged["wealth"].iloc[-1],
            "End-value reduction": no_cost["wealth"].iloc[-1] - charged["wealth"].iloc[-1],
            "Trading expenses": charged["transaction_cost"].sum(),
        })
    return pd.DataFrame(rows), pd.DataFrame(sensitivity)


def schedule_bar(
    table: pd.DataFrame, field: str, selected_schedule: str, tickformat: str,
    tickprefix: str = "",
) -> go.Figure:
    """Render a schedule comparison with the current schedule highlighted."""
    figure = go.Figure(go.Bar(
        x=table["Schedule"], y=table[field],
        marker_color=[
            SELECTED_COLOR if label == selected_schedule else COMPARISON_COLOR
            for label in table["Schedule"]
        ],
        hovertemplate="%{x}<br>" + tickprefix + "%{y:" + tickformat + "}<extra></extra>",
    ))
    figure.update_layout(
        height=285,
        margin={"l": 8, "r": 12, "t": 8, "b": 12},
        yaxis={"title": field, "tickformat": tickformat, "tickprefix": tickprefix, "rangemode": "tozero"},
        xaxis={"title": None, "categoryorder": "array", "categoryarray": list(SCHEDULES.values())},
        showlegend=False,
    )
    return figure


def render_allocation(
    daily_returns: pd.DataFrame,
    initial_date: pd.Timestamp,
    portfolio: str,
    rebalance: str,
    cost_bps: float,
) -> None:
    """Show how allocation weights and hypothetical trading costs change over time."""
    target = portfolio_allocations(daily_returns.columns)[portfolio]
    result, weights = simulate_allocation(daily_returns, portfolio, rebalance, cost_bps)
    ending = weights.iloc[-1]
    drift = ending - target
    selected_schedule = SCHEDULES[rebalance]

    st.subheader("Allocation lab")
    st.caption(
        f"{portfolio} · {selected_schedule} rebalancing · "
        f"{daily_returns.index[0]:%d %b %Y} – {daily_returns.index[-1]:%d %b %Y}"
    )

    metrics = st.columns(4)
    with metrics[0].container(border=True):
        st.metric("Cumulative turnover", f"{result['turnover'].sum():.1%}")
        st.caption("One-way turnover")
    with metrics[1].container(border=True):
        st.metric("Trade days", f"{result['turnover'].gt(1e-12).sum():,}")
        st.caption("Days with weight changes from rebalancing")
    with metrics[2].container(border=True):
        st.metric("Trading expenses", f"${result['transaction_cost'].sum():,.2f}")
        st.caption(f"{cost_bps:g} bps per traded dollar")
    with metrics[3].container(border=True):
        st.metric("Largest ending drift", f"{drift.abs().max() * 100:.2f} pp")
        st.caption("Ending versus target weights")

    drift_column, target_column = st.columns([1.7, 1], gap="medium")
    with drift_column.container(border=True):
        st.markdown("**Weight drift over time**")
        st.caption("Daily ending weights. The chart begins at the initial target allocation.")
        initial = pd.DataFrame([target], index=pd.DatetimeIndex([initial_date]))
        weight_history = pd.concat([initial, weights])
        show_plotly_chart(
            weight_drift_chart(weight_history), width="stretch", key="allocation_drift",
            config={"displaylogo": False},
        )

    with target_column.container(border=True):
        st.markdown("**Target vs ending weights**")
        st.caption("Portfolio weights at the beginning and end of the selected period.")
        table = pd.DataFrame({
            "ETF": target.index,
            "Target": target.to_numpy(),
            "Ending": ending.to_numpy(),
            "Drift (pp)": drift.to_numpy() * 100,
        })
        st.dataframe(
            table, hide_index=True, width="stretch", key="allocation_weights",
            height=330,
            column_config={
                "Target": st.column_config.NumberColumn(format="percent"),
                "Ending": st.column_config.NumberColumn(format="percent"),
                "Drift (pp)": st.column_config.NumberColumn(format="%+.2f"),
            },
        )

    comparisons, sensitivity = schedule_comparison(daily_returns, portfolio, cost_bps)
    with st.container(border=True):
        st.markdown("**Rebalancing schedule comparison**")
        st.caption(
            f"Same target allocation and date range · "
            f"{cost_bps:g} bps per traded dollar."
        )
        st.dataframe(
            comparisons, hide_index=True, width="stretch", key="allocation_schedules",
            column_config={
                "End value": st.column_config.NumberColumn(format="dollar"),
                "Turnover": st.column_config.NumberColumn(format="percent"),
                "Trade days": st.column_config.NumberColumn(format="%d"),
                "Trading expenses": st.column_config.NumberColumn(format="dollar"),
            },
        )

    turnover_column, costs_column = st.columns(2, gap="medium")
    with turnover_column.container(border=True):
        st.markdown("**Trading turnover by schedule**")
        st.caption("Cumulative one-way turnover over the selected period. Selected schedule highlighted.")
        show_plotly_chart(
            schedule_bar(comparisons, "Turnover", selected_schedule, ".0%"),
            width="stretch", key="allocation_turnover", config={"displaylogo": False},
        )
    with costs_column.container(border=True):
        st.markdown("**Transaction-cost sensitivity**")
        st.caption("Reduction in ending wealth at 10 bps versus zero trading costs.")
        figure = schedule_bar(sensitivity, "End-value reduction", selected_schedule, ",.2f", "$")
        figure.update_traces(
            customdata=sensitivity[["Zero-cost end value", "10 bps end value", "Trading expenses"]],
            hovertemplate=(
                "%{x}<br>Zero-cost value: $%{customdata[0]:,.2f}"
                "<br>10 bps value: $%{customdata[1]:,.2f}"
                "<br>Trading expenses: $%{customdata[2]:,.2f}"
                "<br>End-value reduction: $%{y:,.2f}<extra></extra>"
            ),
        )
        show_plotly_chart(figure, width="stretch", key="allocation_costs", config={"displaylogo": False})

    st.caption(
        "Long-only illustrative allocations · Rebalancing uses prior-session weights · "
        "Trading costs are hypothetical, charged on estimated purchases and sales · "
        "Initial funding incurs no modeled trading expense"
    )

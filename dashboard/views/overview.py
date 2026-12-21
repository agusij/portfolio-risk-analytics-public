"""Portfolio Overview page."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.theme import show_plotly_chart
from dashboard.data import ASSET_COLORS, BENCHMARK_PORTFOLIO, INITIAL_VALUE, compare_allocations
from src.portfolio import portfolio_allocations


def render_overview(
    daily_returns: pd.DataFrame,
    initial_date: pd.Timestamp,
    portfolio: str,
    rebalance: str,
    cost_bps: float,
    data_source: str = "Yahoo Finance",
) -> None:
    """Render the selected alternative and comparable benchmark performance."""
    wealth, _, summary = compare_allocations(daily_returns, rebalance, cost_bps)
    selected = summary.loc[portfolio]
    benchmark = summary.loc[BENCHMARK_PORTFOLIO]

    st.subheader("Portfolio overview")
    st.caption(
        f"{portfolio} · {daily_returns.index[0]:%d %b %Y} – "
        f"{daily_returns.index[-1]:%d %b %Y} · {len(daily_returns):,} return sessions"
    )

    metrics = st.columns(4)
    with metrics[0].container(border=True):
        st.metric("Portfolio value", f"${selected['End value']:,.0f}")
        st.caption(f"Starting value ${INITIAL_VALUE:,.0f}")
    with metrics[1].container(border=True):
        st.metric("Cumulative return", f"{selected['cumulative_return']:+.1%}")
        st.caption(f"SPY {benchmark['cumulative_return']:+.1%}")
    with metrics[2].container(border=True):
        st.metric("Annualized return", f"{selected['annualized_return']:.1%}")
        st.caption("Geometric return")
    with metrics[3].container(border=True):
        st.metric("Maximum drawdown", f"{selected['max_drawdown']:.1%}")
        st.caption("Peak-to-trough loss")

    performance_column, allocation_column = st.columns([1.7, 1], gap="medium")
    with performance_column.container(border=True):
        st.markdown("**Portfolio vs SPY**")
        st.caption("Growth of $10,000 · daily values")
        initial = pd.DataFrame(
            INITIAL_VALUE,
            index=pd.DatetimeIndex([initial_date]),
            columns=wealth.columns,
        )
        chart_wealth = pd.concat([initial, wealth])

        fig = go.Figure()
        fig.add_scatter(
            x=chart_wealth.index,
            y=chart_wealth[portfolio],
            name=portfolio,
            mode="lines",
            line={"color": "#2498B8", "width": 2.5},
            hovertemplate="%{x|%d %b %Y}<br>$%{y:,.2f}<extra>%{fullData.name}</extra>",
        )
        if portfolio != BENCHMARK_PORTFOLIO:
            fig.add_scatter(
                x=chart_wealth.index,
                y=chart_wealth[BENCHMARK_PORTFOLIO],
                name=BENCHMARK_PORTFOLIO,
                mode="lines",
                line={"color": "#74879C", "width": 2, "dash": "dash"},
                hovertemplate="%{x|%d %b %Y}<br>$%{y:,.2f}<extra>%{fullData.name}</extra>",
            )
        fig.update_layout(
            height=330,
            margin={"l": 8, "r": 12, "t": 8, "b": 12},
            legend={"orientation": "h", "y": 1.08},
            hovermode="x unified",
            yaxis={"tickprefix": "$", "tickformat": ",.0f", "title": "Portfolio value"},
            xaxis={"title": None},
        )
        show_plotly_chart(fig, width="stretch", key="overview_wealth", config={"displaylogo": False})

    with allocation_column.container(border=True):
        st.markdown("**Target allocation**")
        st.caption("Starting portfolio weights")
        allocation = portfolio_allocations(daily_returns.columns)[portfolio]
        fig = go.Figure(go.Bar(
            x=allocation.values,
            y=allocation.index,
            orientation="h",
            marker_color=[ASSET_COLORS[ticker] for ticker in allocation.index],
            text=[f"{weight:.1%}" for weight in allocation],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>Target weight %{x:.1%}<extra></extra>",
        ))
        fig.update_layout(
            height=330,
            margin={"l": 8, "r": 40, "t": 8, "b": 12},
            xaxis={"range": [0, 1.12], "tickformat": ".0%", "showgrid": False},
            yaxis={"autorange": "reversed", "title": None},
            showlegend=False,
        )
        show_plotly_chart(fig, width="stretch", key="overview_allocation", config={"displaylogo": False})

    with st.container(border=True):
        st.markdown("**Allocation comparison**")
        st.caption("Same period, rebalancing schedule and transaction-cost assumption.")
        table = summary.reset_index().rename(columns={
            "cumulative_return": "Total return",
            "annualized_return": "Ann. return",
            "annualized_volatility": "Volatility",
            "sharpe_ratio": "Sharpe",
            "max_drawdown": "Drawdown",
        })
        columns = ["Portfolio", "End value", "Total return", "Ann. return", "Volatility", "Sharpe", "Drawdown"]
        table = table[columns]
        st.dataframe(
            table,
            hide_index=True,
            width="stretch",
            key="overview_comparison",
            column_config={
                "Portfolio": st.column_config.TextColumn("Portfolio", width="large"),
                "End value": st.column_config.NumberColumn(format="dollar"),
                "Total return": st.column_config.NumberColumn(format="percent"),
                "Ann. return": st.column_config.NumberColumn(format="percent"),
                "Volatility": st.column_config.NumberColumn(format="percent"),
                "Sharpe": st.column_config.NumberColumn(format="%.2f"),
                "Drawdown": st.column_config.NumberColumn(format="percent"),
            },
        )

    st.caption(
        f"{data_source} · Daily adjusted returns · Illustrative allocations · "
        "252-session annualization · 0% annual Sharpe reference"
    )

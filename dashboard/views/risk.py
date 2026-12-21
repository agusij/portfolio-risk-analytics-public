"""Historical risk analysis for the selected portfolio and ETF universe."""

from itertools import combinations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.theme import show_plotly_chart
from dashboard.data import BENCHMARK_PORTFOLIO, compare_allocations
from src.risk_metrics import drawdown_series, historical_var_es


PORTFOLIO_COLOR = "#2498B8"
BENCHMARK_COLOR = "#74879C"


def format_ratio(value: float) -> str:
    return f"{value:.2f}" if np.isfinite(value) else "N/A"


def risk_timeseries(
    series: pd.DataFrame, portfolio: str, y_title: str
) -> go.Figure:
    """Draw the portfolio and benchmark with shared date and percentage axes."""
    figure = go.Figure()
    for name in dict.fromkeys([portfolio, BENCHMARK_PORTFOLIO]):
        figure.add_scatter(
            x=series.index,
            y=series[name],
            name=name,
            mode="lines",
            line={
                "color": PORTFOLIO_COLOR if name == portfolio else BENCHMARK_COLOR,
                "width": 2.4 if name == portfolio else 1.8,
                "dash": "solid" if name == portfolio else "dash",
            },
            hovertemplate="%{x|%d %b %Y}<br>%{y:.2%}<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(
        height=330,
        margin={"l": 8, "r": 12, "t": 8, "b": 12},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08},
        yaxis={"title": y_title, "tickformat": ".0%"},
        xaxis={"title": None},
    )
    return figure


def correlation_chart(correlation: pd.DataFrame, pair: tuple[str, str]) -> go.Figure:
    """Display asset correlations on a fixed -1 to +1 scale."""
    tickers = list(correlation.columns)
    positions = list(range(len(tickers)))
    figure = go.Figure(go.Heatmap(
        z=correlation.to_numpy(),
        x=positions,
        y=positions,
        customdata=[
            [[column, row] for column in tickers] for row in tickers
        ],
        zmin=-1,
        zmax=1,
        colorscale=[[0, "#B91C1C"], [0.5, "#ECF1F5"], [1, "#176AA5"]],
        colorbar={"tickvals": [-1, 0, 1], "thickness": 10, "len": 0.75},
        xgap=3,
        ygap=3,
        hovertemplate="%{customdata[1]} / %{customdata[0]}<br>Correlation: %{z:.3f}<extra></extra>",
        hoverongaps=False,
    ))
    for row, row_ticker in enumerate(tickers):
        for column, column_ticker in enumerate(tickers):
            value = correlation.loc[row_ticker, column_ticker]
            if np.isfinite(value):
                figure.add_annotation(
                    x=column, y=row, text=f"{value:.2f}", showarrow=False,
                    font={"size": 12, "color": "#FFFFFF" if abs(value) >= 0.78 else "#16263B"},
                )
    first, second = map(tickers.index, pair)
    for row, column in [(first, second), (second, first)]:
        figure.add_shape(
            type="rect", x0=column - 0.49, x1=column + 0.49,
            y0=row - 0.49, y1=row + 0.49,
            line={"color": "#2498B8", "width": 3},
        )
    figure.update_layout(
        height=315,
        margin={"l": 8, "r": 8, "t": 8, "b": 8},
        xaxis={"tickmode": "array", "tickvals": positions, "ticktext": tickers, "side": "top",
               "showgrid": False, "zeroline": False},
        yaxis={"tickmode": "array", "tickvals": positions, "ticktext": tickers,
               "autorange": "reversed", "showgrid": False, "zeroline": False},
    )
    return figure


def render_risk(
    daily_returns: pd.DataFrame,
    initial_date: pd.Timestamp,
    portfolio: str,
    rebalance: str,
    cost_bps: float,
) -> None:
    """Show historical portfolio risk with shared allocation and period filters."""
    _, portfolio_returns, summary = compare_allocations(daily_returns, rebalance, cost_bps)
    selected = summary.loc[portfolio]

    title, confidence_column = st.columns([3, 1], vertical_alignment="center")
    with title:
        st.subheader("Risk analysis")
        st.caption(
            f"{portfolio} · {len(daily_returns):,} return sessions · "
            f"{daily_returns.index[0]:%d %b %Y} – {daily_returns.index[-1]:%d %b %Y}"
        )
    # Keep the choice when the user switches to a different dashboard tab.
    confidence_options = [0.95, 0.99]
    confidence_column.selectbox(
        "Tail confidence",
        confidence_options,
        index=confidence_options.index(st.session_state.get("risk_confidence", 0.95)),
        format_func=lambda value: f"{value:.0%} confidence",
        key="risk_confidence_widget",
        on_change=lambda: st.session_state.update(
            risk_confidence=st.session_state["risk_confidence_widget"]
        ),
    )
    confidence = st.session_state.get("risk_confidence", 0.95)

    tail = pd.DataFrame(
        {name: historical_var_es(portfolio_returns[name], confidence) for name in portfolio_returns},
        index=["VaR", "Expected shortfall"],
    ).T
    var = tail.loc[portfolio, "VaR"]
    expected_shortfall = tail.loc[portfolio, "Expected shortfall"]

    metrics = st.columns(4)
    with metrics[0].container(border=True):
        st.metric("Annualized volatility", f"{selected['annualized_volatility']:.2%}")
        st.caption("252-session convention")
    with metrics[1].container(border=True):
        st.metric("Sharpe ratio", format_ratio(selected["sharpe_ratio"]))
        st.caption("0% annual reference")
    with metrics[2].container(border=True):
        st.metric("Historical VaR", f"{var:.2%}")
        st.caption("One-day loss quantile")
    with metrics[3].container(border=True):
        st.metric("Expected shortfall", f"{expected_shortfall:.2%}")
        st.caption("Mean loss in the worst tail")

    drawdown_column, correlation_column = st.columns([1.7, 1], gap="medium")
    with drawdown_column.container(border=True):
        st.markdown("**Drawdown history**")
        st.caption(f"Daily peak-to-trough moves · maximum loss {selected['max_drawdown']:.2%}")
        drawdowns = portfolio_returns.apply(drawdown_series)
        initial = pd.DataFrame(0.0, index=pd.DatetimeIndex([initial_date]), columns=drawdowns.columns)
        drawdowns = pd.concat([initial, drawdowns])
        figure = risk_timeseries(drawdowns, portfolio, "Drawdown")
        figure.add_hline(y=0, line_dash="dot", line_color=BENCHMARK_COLOR, opacity=0.6)
        figure.update_yaxes(rangemode="tozero")
        figure.update_layout(height=420)
        show_plotly_chart(figure, width="stretch", key="risk_drawdown", config={"displaylogo": False})

    with correlation_column.container(border=True):
        st.markdown("**Asset correlations**")
        st.caption("Pearson correlation of daily ETF returns across the selected period.")
        correlation = daily_returns.corr()
        pairs = list(combinations(daily_returns.columns, 2))
        default_pair = ("SPY", "TLT")
        pair = st.selectbox(
            "Inspect asset pair", pairs, index=pairs.index(default_pair),
            format_func=lambda value: " / ".join(value), key="risk_correlation_pair",
        )
        show_plotly_chart(
            correlation_chart(correlation, pair), width="stretch", key="risk_correlation",
            config={"displaylogo": False, "scrollZoom": False},
        )
        coefficient = correlation.loc[pair[0], pair[1]]
        st.caption(f"{pair[0]} / {pair[1]} · {format_ratio(coefficient)} correlation")

    volatility_column, distribution_column = st.columns(2, gap="medium")
    with volatility_column.container(border=True):
        st.markdown("**Rolling volatility**")
        window = st.selectbox(
            "Rolling window", [21, 63, 126], index=1,
            format_func=lambda value: f"{value} trading sessions", key="risk_volatility_window",
        )
        st.caption("Annualized trailing standard deviation of daily net returns.")
        if len(portfolio_returns) < window:
            st.info(f"Select a period with at least {window} trading sessions to display this rolling measure.")
        else:
            rolling = portfolio_returns.rolling(window, min_periods=window).std() * np.sqrt(252)
            figure = risk_timeseries(rolling, portfolio, "Annualized volatility")
            show_plotly_chart(figure, width="stretch", key="risk_rolling_vol", config={"displaylogo": False})

    with distribution_column.container(border=True):
        st.markdown("**Historical loss distribution**")
        st.caption(f"{confidence:.0%} VaR and Expected Shortfall · positive values represent losses.")
        figure = go.Figure(go.Histogram(
            x=-portfolio_returns[portfolio],
            histnorm="probability",
            nbinsx=70,
            marker_color="#74879C",
            opacity=0.8,
            name="Daily losses",
            hovertemplate="Loss: %{x:.2%}<br>Share: %{y:.2%}<extra></extra>",
        ))
        for value, label, color in [(var, "VaR", "#2498B8"), (expected_shortfall, "ES", "#DA705E")]:
            figure.add_vline(
                x=value,
                line_dash="dash",
                line_color=color,
                line_width=2,
                name=f"{label} {value:.2%}",
                showlegend=True,
            )
        figure.update_layout(
            height=330,
            margin={"l": 8, "r": 12, "t": 8, "b": 12},
            xaxis={"title": "Daily loss", "tickformat": ".0%"},
            yaxis={"title": "Share of observations", "tickformat": ".0%"},
            legend={"orientation": "h", "y": 1.08},
        )
        show_plotly_chart(figure, width="stretch", key="risk_loss_distribution", config={"displaylogo": False})
        st.caption(f"Effective tail observations: {len(portfolio_returns) * (1 - confidence):.2f}")

    with st.container(border=True):
        st.markdown("**Risk comparison**")
        st.caption(f"Same filters for all portfolios · {confidence:.0%} historical one-session loss estimates.")
        comparison = summary[[
            "annualized_volatility", "sharpe_ratio", "sortino_ratio", "max_drawdown"
        ]].join(tail).rename(columns={
            "annualized_volatility": "Volatility",
            "sharpe_ratio": "Sharpe",
            "sortino_ratio": "Sortino",
            "max_drawdown": "Drawdown",
        }).reset_index()
        st.dataframe(
            comparison,
            hide_index=True,
            width="stretch",
            key="risk_comparison",
            column_config={
                "Portfolio": st.column_config.TextColumn(width="large"),
                "Volatility": st.column_config.NumberColumn(format="percent"),
                "Sharpe": st.column_config.NumberColumn(format="%.2f"),
                "Sortino": st.column_config.NumberColumn(format="%.2f"),
                "Drawdown": st.column_config.NumberColumn(format="percent"),
                "VaR": st.column_config.NumberColumn(format="percent"),
                "Expected shortfall": st.column_config.NumberColumn(format="percent"),
            },
        )

    st.caption(
        "Historical estimates · Daily net portfolio returns · "
        "Empirical loss quantiles and probability-weighted worst-tail means"
    )

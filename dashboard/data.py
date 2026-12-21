"""Verified market-data loading and shared dashboard simulations."""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from src.data_loader import TICKERS, load_processed_snapshot
from src.demo_data import generate_demo_market_data
from src.portfolio import portfolio_allocations, simulate_portfolio
from src.risk_metrics import summarize_risk


INITIAL_VALUE = 10_000.0
BENCHMARK_PORTFOLIO = "SPY benchmark"
ASSET_COLORS = {
    "SPY": "#468dee", "QQQ": "#a489ed", "IWM": "#dc79ae",
    "EFA": "#30b7cb", "EEM": "#4aac91", "TLT": "#ee9a5c", "GLD": "#dbb64d",
}
SCHEDULES = {
    "buy_and_hold": "Buy & hold",
    "daily": "Daily",
    "monthly": "Monthly",
    "quarterly": "Quarterly",
    "annual": "Annual",
}


@st.cache_data(show_spinner=False)
def load_dashboard_data(manifest_path: Path) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Load a verified snapshot and use only its complete common return panel."""
    data, _ = load_processed_snapshot(manifest_path)
    return validated_return_panel(data)


@st.cache_data(show_spinner=False)
def load_demo_data() -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Load reproducible fictional observations through the same quality checks."""
    return validated_return_panel(generate_demo_market_data())


def validated_return_panel(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Validate complete aligned adjusted-price returns for analysis."""
    if set(data["ticker"].unique()) != set(TICKERS):
        raise ValueError("The processed snapshot does not contain the full ETF universe.")
    if data.duplicated(["ticker", "date"]).any() or not data["valid_price_observation"].all():
        raise ValueError("Investigate invalid prices or duplicate trading dates before simulation.")

    prices = data.pivot(index="date", columns="ticker", values="adj_close").sort_index()
    returns = data.pivot(index="date", columns="ticker", values="daily_return").sort_index()
    prices = prices.loc[:, list(TICKERS)]
    returns = returns.loc[:, list(TICKERS)]

    if not returns.iloc[0].isna().all():
        raise ValueError("Expected an undefined return on the initial trading date.")
    daily_returns = returns.iloc[1:]
    if len(daily_returns) < 2 or not np.isfinite(daily_returns).all().all():
        raise ValueError("The snapshot has incomplete daily-return coverage.")
    if not np.allclose(daily_returns, prices.pct_change(fill_method=None).iloc[1:]):
        raise ValueError("The processed returns do not reconcile to adjusted prices.")

    return daily_returns, prices.index


@st.cache_data(show_spinner=False)
def simulate_allocation(
    daily_returns: pd.DataFrame, portfolio: str, rebalance: str, cost_bps: float
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run a preset allocation and cache its daily results and weight history."""
    target = portfolio_allocations(daily_returns.columns)[portfolio]
    return simulate_portfolio(
        daily_returns,
        target,
        rebalance=rebalance,
        cost_bps=cost_bps,
        initial_value=INITIAL_VALUE,
    )


@st.cache_data(show_spinner=False)
def compare_allocations(
    daily_returns: pd.DataFrame, rebalance: str, cost_bps: float
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Calculate daily wealth, net returns and risk summaries for the five presets."""
    allocations = portfolio_allocations(daily_returns.columns)
    histories = {}
    portfolio_returns = {}
    summaries = []

    for name in allocations.columns:
        result, _ = simulate_allocation(daily_returns, name, rebalance, cost_bps)
        histories[name] = result["wealth"]
        portfolio_returns[name] = result["daily_return"]
        summaries.append({
            "Portfolio": name,
            "End value": result["wealth"].iloc[-1],
            **summarize_risk(result["daily_return"]),
        })

    wealth = pd.DataFrame(histories)
    summary = pd.DataFrame(summaries).set_index("Portfolio")
    return wealth, pd.DataFrame(portfolio_returns), summary

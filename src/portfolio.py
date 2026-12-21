"""Historical long-only portfolio simulation using validated daily returns."""

import numpy as np
import pandas as pd


def portfolio_allocations(tickers) -> pd.DataFrame:
    """Illustrative long-only allocations used in the analysis and dashboard."""
    allocations = pd.DataFrame({
        "SPY benchmark": {"SPY": 1.0},
        "60/40 equity/bond": {"SPY": 0.6, "TLT": 0.4},
        "60/30/10 equity/bond/gold": {"SPY": 0.6, "TLT": 0.3, "GLD": 0.1},
        "Equal weight seven ETFs": dict.fromkeys(tickers, 1 / len(tickers)),
        "Global multi-asset": {
            "SPY": 0.25, "QQQ": 0.10, "IWM": 0.10, "EFA": 0.15,
            "EEM": 0.10, "TLT": 0.20, "GLD": 0.10,
        },
    }).fillna(0).reindex(tickers, fill_value=0)
    if not np.allclose(allocations.sum(axis=0), 1):
        raise ValueError("The complete seven-ETF universe is required for these allocations.")
    return allocations


def simulate_portfolio(
    returns: pd.DataFrame,
    target_weights: pd.Series,
    rebalance: str = "monthly",
    cost_bps: float = 0.0,
    initial_value: float = 10_000.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return daily portfolio results and end-of-session asset weights.

    Rebalance at the start of the first trading session of each scheduled
    period using the previous session's closing weights. Initial allocations
    are funded without transaction costs. Costs are charged on estimated
    gross traded notional (buys plus sells), as a fraction of pre-trade wealth.
    """
    periods = {"daily": "D", "monthly": "M", "quarterly": "Q", "annual": "Y"}
    if rebalance not in (*periods, "buy_and_hold"):
        raise ValueError(f"Unknown rebalancing schedule: {rebalance}")
    if not np.isfinite(cost_bps) or cost_bps < 0 or cost_bps >= 10_000:
        raise ValueError("Cost must be between zero and 10,000 basis points.")
    if not np.isfinite(initial_value) or initial_value <= 0:
        raise ValueError("Initial value must be positive.")
    if (
        returns.empty or not isinstance(returns.index, pd.DatetimeIndex)
        or not returns.index.is_unique or not returns.index.is_monotonic_increasing
        or not returns.columns.is_unique
    ):
        raise ValueError("Use a nonempty return panel with unique, sorted dates and assets.")
    if (
        not target_weights.index.is_unique
        or not target_weights.index.isin(returns.columns).all()
    ):
        raise ValueError("Each target asset must appear once in the return panel.")

    target = target_weights.reindex(returns.columns, fill_value=0).astype(float).to_numpy()
    if not np.isfinite(target).all() or (target < 0).any() or not np.isclose(target.sum(), 1):
        raise ValueError("Long-only target weights must be finite and sum to one.")
    target = target / target.sum()
    values = returns.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -1).any():
        raise ValueError("Portfolio simulation requires finite daily returns above -100%.")

    scheduled = np.zeros(len(returns), dtype=bool)
    if rebalance != "buy_and_hold":
        labels = returns.index.to_period(periods[rebalance])
        scheduled[1:] = labels[1:] != labels[:-1]

    weights = target.copy()
    wealth = initial_value
    history = []
    end_weights = []
    for day_returns, rebalance_today in zip(values, scheduled):
        turnover = 0.0
        if rebalance_today:
            turnover = float(np.abs(target - weights).sum() / 2)
            weights = target.copy()

        cost_fraction = 2 * turnover * cost_bps / 10_000
        if cost_fraction >= 1:
            raise ValueError("Rebalancing costs exhaust portfolio wealth.")
        cost_amount = wealth * cost_fraction
        asset_growth = 1 + day_returns
        gross_factor = float(weights @ asset_growth)
        net_factor = (1 - cost_fraction) * gross_factor
        wealth *= net_factor

        # Costs are deducted proportionally, so drift depends on asset returns.
        weights = weights * asset_growth / gross_factor
        history.append({
            "daily_return": net_factor - 1,
            "gross_return": gross_factor - 1,
            "wealth": wealth,
            "turnover": turnover,
            "transaction_cost": cost_amount,
            "rebalanced": bool(rebalance_today),
        })
        end_weights.append(weights.copy())

    results = pd.DataFrame(history, index=returns.index)
    weight_history = pd.DataFrame(end_weights, index=returns.index, columns=returns.columns)
    return results, weight_history

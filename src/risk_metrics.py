"""Historical performance and risk measures for validated daily returns."""

import numpy as np
import pandas as pd


def _validated_returns(returns: pd.Series) -> pd.Series:
    values = returns.astype(float)
    if len(values) < 2 or not np.isfinite(values).all() or values.le(-1).any():
        raise ValueError("Provide at least two finite consecutive returns above -100%.")
    return values


def drawdown_series(returns: pd.Series) -> pd.Series:
    """Drawdown from the highest historical wealth, including initial wealth of 1."""
    values = _validated_returns(returns)
    wealth = (1 + values).cumprod()
    return wealth / wealth.cummax().clip(lower=1) - 1


def historical_var_es(returns: pd.Series, confidence: float = 0.95) -> tuple[float, float]:
    """Empirical one-period loss quantile and probability-weighted worst-tail mean."""
    values = _validated_returns(returns)
    if not 0 < confidence < 1:
        raise ValueError("Confidence must lie between zero and one.")

    losses = -values.to_numpy()
    var = float(np.quantile(losses, confidence, method="inverted_cdf"))

    # Fractionally weight the last observation when the desired tail has
    # a non-integer number of observations.
    sorted_losses = np.sort(losses)[::-1]
    tail_count = len(losses) * (1 - confidence)
    weights = np.clip(tail_count - np.arange(len(losses)), 0, 1)
    es = float(np.dot(sorted_losses, weights) / weights.sum())
    return var, es


def summarize_risk(
    returns: pd.Series,
    sessions_per_year: int = 252,
    risk_free_annual: float = 0.0,
    target_annual: float = 0.0,
) -> dict[str, float]:
    """Compute historical return, volatility, Sharpe, Sortino and drawdown."""
    values = _validated_returns(returns)
    if sessions_per_year <= 0 or risk_free_annual <= -1 or target_annual <= -1:
        raise ValueError("Use positive annualization frequency and reference rates above -100%.")

    cumulative_return = float((1 + values).prod() - 1)
    annualized_return = (1 + cumulative_return) ** (sessions_per_year / len(values)) - 1
    volatility = float(values.std(ddof=1) * np.sqrt(sessions_per_year))

    risk_free_daily = (1 + risk_free_annual) ** (1 / sessions_per_year) - 1
    target_daily = (1 + target_annual) ** (1 / sessions_per_year) - 1
    excess_return = float((values - risk_free_daily).mean() * sessions_per_year)
    target_excess = values - target_daily
    downside_deviation = float(np.sqrt(np.minimum(target_excess, 0).pow(2).mean() * sessions_per_year))

    sharpe = excess_return / volatility if volatility > 0 else np.nan
    sortino = float(target_excess.mean() * sessions_per_year / downside_deviation) if downside_deviation > 0 else np.nan

    return {
        "observations": len(values),
        "cumulative_return": cumulative_return,
        "annualized_return": annualized_return,
        "annualized_volatility": volatility,
        "downside_deviation": downside_deviation,
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "max_drawdown": float(drawdown_series(values).min()),
    }

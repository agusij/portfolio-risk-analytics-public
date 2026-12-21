"""Deterministic, fictional ETF return series for the public dashboard demo."""

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from src.data_cleaning import prepare_market_data
from src.data_loader import TICKERS


DEMO_SOURCE = "Synthetic demo data"
DEMO_START = "2015-01-01"
DEMO_END = "2025-12-31"
DEMO_SEED = 42


def generate_demo_raw_data() -> pd.DataFrame:
    """Generate fictitious OHLC observations with a common calendar and fixed seed.

    Parameters are illustrative modeling choices made independently of market
    observations. Ticker labels represent hypothetical asset exposures. The
    simulated paths are not calibrated to historical returns or event outcomes.
    """
    dates = xcals.get_calendar("XNYS").sessions_in_range(DEMO_START, DEMO_END).as_unit("ns")
    rng = np.random.default_rng(DEMO_SEED)
    count = len(dates)
    equity_factor = rng.normal(0.00025, 0.010, count)
    bond_factor = rng.normal(0.00008, 0.006, count)
    gold_factor = rng.normal(0.00012, 0.008, count)

    # Illustrative shocks exercise the same historical-window controls without
    # using measured market movements or matching an actual market trajectory.
    covid = (dates >= "2020-02-20") & (dates <= "2020-03-23")
    equity_factor[covid] -= 0.006
    rising_rates = (dates >= "2022-01-03") & (dates <= "2022-12-30")
    equity_factor[rising_rates] -= 0.0005
    bond_factor[rising_rates] -= 0.0004
    april = (dates >= "2025-04-03") & (dates <= "2025-04-09")
    equity_factor[april] += np.linspace(-0.02, 0.02, april.sum())

    exposures = [
        (1.0, 0.0, 0.0, 0.003), (1.25, 0.0, 0.0, 0.006),
        (1.15, 0.0, 0.0, 0.007), (0.8, 0.0, 0.0, 0.006),
        (0.9, 0.0, 0.0, 0.009), (-0.12, 1.0, 0.0, 0.003),
        (0.0, 0.0, 1.0, 0.004),
    ]
    observations = []
    for ticker, (equity, bond, gold, noise) in zip(TICKERS, exposures):
        daily = equity * equity_factor + bond * bond_factor + gold * gold_factor + rng.normal(0, noise, count)
        daily[0] = 0.0
        daily[120] = 0.0  # Illustrative unchanged close for audit practice.
        if ticker == "SPY":
            daily[200] = 0.12  # Fictional extreme move for audit practice.
        close = 100.0 * np.exp(np.cumsum(daily))
        dividends = np.zeros(count)
        dividends[350] = 0.01 * close[349]
        adjusted = close.copy()
        adjusted[:350] *= 0.99
        opening = np.r_[close[0], close[:-1]]
        spread = rng.uniform(0.001, 0.008, count)
        observations.append(pd.DataFrame({
            "ticker": ticker, "date": dates,
            "Open": opening, "Close": close, "Adj Close": adjusted,
            "High": np.maximum(opening, close) * (1 + spread),
            "Low": np.minimum(opening, close) * (1 - spread),
            "Volume": rng.integers(10_000, 1_000_000, count),
            "Dividends": dividends, "Stock Splits": 0.0,
        }))
    return pd.concat(observations, ignore_index=True)


def generate_demo_market_data() -> pd.DataFrame:
    """Apply the same quality and adjusted-return rules as the real pipeline."""
    raw = generate_demo_raw_data()
    dates = pd.DatetimeIndex(raw["date"].unique()).sort_values()
    return prepare_market_data(raw, dates)

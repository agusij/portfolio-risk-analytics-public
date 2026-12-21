"""Standardize audited market observations and preserve review flags."""

import numpy as np
import pandas as pd


PRICE_COLUMNS = ["open", "high", "low", "close", "adj_close"]
OHLC_COLUMNS = ["open", "high", "low", "close"]
EXTREME_RETURN_THRESHOLD = 0.10
ADJUSTMENT_CHANGE_THRESHOLD = 0.00001


def prepare_market_data(raw: pd.DataFrame, expected_sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Retain every observation and calculate returns on valid consecutive sessions."""
    data = raw.rename(columns={
        "Open": "open", "High": "high", "Low": "low", "Close": "close",
        "Adj Close": "adj_close", "Volume": "volume", "Dividends": "dividends",
        "Stock Splits": "stock_splits", "Capital Gains": "capital_gains",
    }).sort_values(["ticker", "date"], kind="stable").reset_index(drop=True)

    source_fields = [column for column in data.columns if column not in ("ticker", "date")]
    data["missing_source_value"] = data[source_fields].isna().any(axis=1)
    data["infinite_numeric"] = np.isinf(data[source_fields].astype(float)).any(axis=1)
    data["duplicate_key"] = data.duplicated(["ticker", "date"], keep=False)
    data["exact_duplicate"] = data.duplicated(
        ["ticker", "date", *source_fields], keep=False
    )
    data["invalid_session"] = ~data["date"].isin(expected_sessions)
    data["missing_price"] = data[PRICE_COLUMNS].isna().any(axis=1)
    data["nonpositive_price"] = data[PRICE_COLUMNS].le(0).any(axis=1)
    data["inconsistent_ohlc"] = (
        (data["high"] < data[OHLC_COLUMNS].max(axis=1))
        | (data["low"] > data[OHLC_COLUMNS].min(axis=1))
    )
    data["missing_volume"] = data["volume"].isna()
    data["negative_volume"] = data["volume"].lt(0)
    data["zero_volume"] = data["volume"].eq(0)
    data["fractional_volume"] = data["volume"].notna() & data["volume"].mod(1).ne(0)

    # Every row is retained. Only valid prices can contribute a daily return.
    invalid_price = (
        data["missing_price"]
        | data["nonpositive_price"]
        | data["inconsistent_ohlc"]
        | ~np.isfinite(data[PRICE_COLUMNS]).all(axis=1)
    )
    data["valid_price_observation"] = ~(
        invalid_price | data["duplicate_key"] | data["invalid_session"]
    )

    session_numbers = pd.Series(
        range(len(expected_sessions)), index=expected_sessions
    )
    session_number = data["date"].map(session_numbers)
    by_ticker = data.groupby("ticker", sort=False)
    first_observation = by_ticker.cumcount().eq(0)
    consecutive_session = session_number.sub(
        session_number.groupby(data["ticker"]).shift()
    ).eq(1)
    previous_valid = by_ticker["valid_price_observation"].shift().eq(True)
    valid_return = data["valid_price_observation"] & previous_valid & consecutive_session

    data["first_observation"] = first_observation
    data["nonconsecutive_session"] = ~first_observation & ~consecutive_session
    data["daily_return"] = by_ticker["adj_close"].pct_change(fill_method=None).where(valid_return)
    data["close_return"] = by_ticker["close"].pct_change(fill_method=None).where(valid_return)
    data["extreme_return"] = data["daily_return"].abs().ge(EXTREME_RETURN_THRESHOLD)
    data["unchanged_close"] = data["close_return"].eq(0)
    data["return_unavailable"] = data["daily_return"].isna()

    action_fields = ["dividends", "stock_splits", "capital_gains"]
    action_fields = [field for field in action_fields if field in data.columns]
    data["corporate_action"] = (
        data[action_fields].notna() & data[action_fields].ne(0)
    ).any(axis=1)
    data["adjustment_factor"] = (data["adj_close"] / data["close"]).where(
        data["valid_price_observation"]
    )
    factor_change = data.groupby("ticker")["adjustment_factor"].pct_change(fill_method=None)
    data["factor_change_without_action"] = (
        factor_change.abs().gt(ADJUSTMENT_CHANGE_THRESHOLD)
        & valid_return
        & ~data["corporate_action"]
    )

    return data

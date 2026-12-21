"""Regression tests for snapshot publication and incomplete provider responses."""

import json
from unittest.mock import patch

import pandas as pd
import pytest

from src.data_loader import (
    TICKERS,
    expected_completed_sessions,
    latest_processed_manifest,
    load_processed_snapshot,
)
from src.refresh_data import refresh_data


def test_completed_session_excludes_session_before_close():
    before_close = pd.Timestamp("2026-12-18T20:00:00Z")
    after_close = pd.Timestamp("2026-12-18T22:00:00Z")
    assert expected_completed_sessions(before_close)[-1] == pd.Timestamp("2026-12-17")
    assert expected_completed_sessions(after_close)[-1] == pd.Timestamp("2026-12-18")


def test_refresh_publishes_complete_snapshot_and_preserves_it_on_partial_download(tmp_path):
    dates = pd.to_datetime(["2026-12-16", "2026-12-17", "2026-12-18"]).as_unit("s")
    history = pd.DataFrame({
        "Open": [100.0, 101.0, 103.0],
        "High": [102.0, 103.0, 105.0],
        "Low": [99.0, 100.0, 102.0],
        "Close": [101.0, 102.0, 104.0],
        "Adj Close": [101.0, 102.0, 104.0],
        "Volume": [1000, 1000, 1000],
        "Dividends": [0.0, 0.0, 0.0],
        "Stock Splits": [0.0, 0.0, 0.0],
    }, index=dates.rename("Date"))

    with patch("src.refresh_data.expected_completed_sessions", return_value=dates.as_unit("ns")):
        with patch("src.data_loader.yf.download", return_value=history):
            published = refresh_data(tmp_path)

        manifest_path = latest_processed_manifest(tmp_path / "data" / "processed")
        assert manifest_path.parent == published
        saved, manifest = load_processed_snapshot(manifest_path)
        assert len(saved) == len(TICKERS) * len(dates)
        assert manifest["as_of"] == "2026-12-18"
        assert saved["daily_return"].count() == len(TICKERS) * (len(dates) - 1)
        assert saved["date"].dtype == "datetime64[ns]"

        def partial_download(ticker, **kwargs):
            return history.iloc[:-1] if ticker == TICKERS[-1] else history

        with patch("src.data_loader.yf.download", side_effect=partial_download):
            with pytest.raises(ValueError, match="different latest available dates"):
                refresh_data(tmp_path)

    assert latest_processed_manifest(tmp_path / "data" / "processed") == manifest_path
    assert len(list((tmp_path / "data" / "processed").glob("market_data_*"))) == 1
    assert len(list((tmp_path / "data" / "raw").glob("yahoo_finance_*"))) == 1
    raw_manifest = tmp_path / "data" / "raw" / manifest["source_snapshot"] / "manifest.json"
    assert len(json.loads(raw_manifest.read_text())["assets"]) == len(TICKERS)

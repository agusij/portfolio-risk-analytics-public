"""Yahoo Finance extraction and verified market-data snapshots."""

import hashlib
import json
from pathlib import Path

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import yfinance as yf


TICKERS = ("SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "GLD")
BENCHMARK = "SPY"
START_DATE = "2015-01-01"
REQUIRED_FIELDS = {
    "Open", "High", "Low", "Close", "Adj Close", "Volume",
    "Dividends", "Stock Splits",
}
DOWNLOAD_OPTIONS = {
    "interval": "1d",
    "auto_adjust": False,
    "actions": True,
    "keepna": True,
    "repair": False,
    "multi_level_index": False,
    "progress": False,
    "threads": False,
}


def expected_completed_sessions(now: pd.Timestamp) -> pd.DatetimeIndex:
    """US equity reference sessions whose scheduled market close has passed."""
    now = pd.Timestamp(now)
    if now.tz is None:
        raise ValueError("Provide a timezone-aware timestamp.")
    now = now.tz_convert("UTC")
    calendar = xcals.get_calendar("XNYS")
    sessions = calendar.sessions_in_range(START_DATE, now.date())
    if not len(sessions):
        raise ValueError("No reference sessions in the requested period.")
    if calendar.session_close(sessions[-1]) > now:
        sessions = sessions[:-1]
    if sessions.tz is not None:
        sessions = sessions.tz_localize(None)
    return sessions.as_unit("ns")


def download_history(expected_sessions: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """Download all seven instruments and require a complete shared session history."""
    end = (expected_sessions[-1] + pd.Timedelta(days=1)).date().isoformat()
    history_by_ticker = {}
    for ticker in TICKERS:
        history = yf.download(ticker, start=START_DATE, end=end, **DOWNLOAD_OPTIONS)
        if history is None or history.empty:
            raise RuntimeError(f"No historical data returned for {ticker}.")
        missing_fields = REQUIRED_FIELDS.difference(history.columns)
        if missing_fields:
            raise ValueError(f"{ticker}: missing fields {sorted(missing_fields)}")
        if (
            not isinstance(history.index, pd.DatetimeIndex)
            or not history.index.is_unique
            or not history.index.is_monotonic_increasing
            or history.index.hasnans
        ):
            raise ValueError(f"{ticker}: invalid or duplicate trading dates.")
        if history.index.tz is not None:
            raise ValueError(f"{ticker}: expected timezone-naive daily session labels.")
        if not all(pd.api.types.is_numeric_dtype(history[col]) for col in history.columns):
            raise ValueError(f"{ticker}: unexpected nonnumeric source field.")
        if not np.isfinite(history[list(REQUIRED_FIELDS)]).all().all():
            raise ValueError(f"{ticker}: required numeric fields contain missing or infinite values.")
        history_by_ticker[ticker] = history
        print(f"{ticker}: {len(history):,} source observations through {history.index[-1].date()}", flush=True)

    # A common provider delay is acceptable if every asset ends on the same
    # completed session, with no gaps in the history. Partial updates fail.
    last_dates = {history.index[-1] for history in history_by_ticker.values()}
    if len(last_dates) != 1:
        raise ValueError("Assets have different latest available dates; retry after the provider updates.")
    last_date = last_dates.pop()
    actual_sessions = expected_sessions[expected_sessions <= last_date]
    if not len(actual_sessions) or actual_sessions[-1] != last_date:
        raise ValueError("Latest source observation is outside the completed session calendar.")
    for ticker, history in history_by_ticker.items():
        if not history.index.as_unit("ns").equals(actual_sessions.rename(history.index.name)):
            raise ValueError(f"{ticker}: trading dates differ from the expected reference sessions.")
    return history_by_ticker


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def latest_processed_manifest(processed_root: Path) -> Path:
    """Find the latest completed processed snapshot, using its actual data date."""
    manifests = list(processed_root.glob("market_data_*/manifest.json"))
    if not manifests:
        raise FileNotFoundError("Run python -m src.refresh_data to create a processed snapshot.")

    def coverage_key(path):
        metadata = json.loads(path.read_text(encoding="utf-8"))
        # Original notebook snapshots precede the refresh pipeline's as_of field.
        if "as_of" in metadata:
            as_of = metadata["as_of"]
        else:
            raw_manifest = processed_root.parent / "raw" / metadata["source_snapshot"] / "manifest.json"
            source = json.loads(raw_manifest.read_text(encoding="utf-8"))
            as_of = min(item["last_date"] for item in source["assets"])
        return pd.Timestamp(as_of), metadata["created_at_utc"]

    return max(manifests, key=coverage_key)


def load_processed_snapshot(manifest_path: Path) -> tuple[pd.DataFrame, dict]:
    """Load a completed snapshot and verify its data and source checksums."""
    metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    data_path = manifest_path.parent / metadata["file"]
    if file_sha256(data_path) != metadata["sha256"]:
        raise ValueError("Processed data checksum does not match the manifest.")
    raw_manifest = manifest_path.parents[2] / "raw" / metadata["source_snapshot"] / "manifest.json"
    if file_sha256(raw_manifest) != metadata["source_manifest_sha256"]:
        raise ValueError("Source manifest checksum does not match the processed manifest.")
    data = pd.read_parquet(data_path)
    if len(data) != metadata["row_count"]:
        raise ValueError("Processed row count does not match the manifest.")
    return data, metadata

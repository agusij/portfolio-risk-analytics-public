"""Download, validate, and publish complete raw and processed market snapshots."""

import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import yfinance as yf

from src.data_cleaning import (
    ADJUSTMENT_CHANGE_THRESHOLD,
    EXTREME_RETURN_THRESHOLD,
    prepare_market_data,
)
from src.data_loader import (
    BENCHMARK,
    DOWNLOAD_OPTIONS,
    START_DATE,
    TICKERS,
    download_history,
    expected_completed_sessions,
    file_sha256,
    latest_processed_manifest,
    load_processed_snapshot,
)


def refresh_data(project_root: Path) -> Path:
    """Fetch full history and publish only after validation and round-trip checks."""
    started_at = pd.Timestamp.now(tz="UTC")
    sessions = expected_completed_sessions(started_at)
    requested_as_of = sessions[-1]
    print(f"Latest completed XNYS session: {requested_as_of.date()}", flush=True)

    history_by_ticker = download_history(sessions)
    as_of = min(history.index[-1] for history in history_by_ticker.values())
    actual_sessions = sessions[sessions <= as_of]
    raw = pd.concat(
        [
            history.assign(ticker=ticker).rename_axis("date").reset_index()
            for ticker, history in history_by_ticker.items()
        ],
        ignore_index=True,
    )
    raw["date"] = raw["date"].astype("datetime64[ns]")
    processed = prepare_market_data(raw, actual_sessions)

    rows_by_ticker = processed.groupby("ticker").size()
    if not rows_by_ticker.reindex(TICKERS).eq(len(actual_sessions)).all():
        raise ValueError("Processed asset coverage is incomplete.")
    if len(processed) != len(raw) or not processed["valid_price_observation"].all():
        raise ValueError("Processing found invalid prices or duplicate session keys.")
    if not processed["return_unavailable"].eq(processed["first_observation"]).all():
        raise ValueError("Processing found unavailable returns beyond the first observation.")
    if processed[["negative_volume", "missing_volume", "fractional_volume"]].any().any():
        raise ValueError("Processing found invalid volume observations.")

    raw_root = project_root / "data" / "raw"
    processed_root = project_root / "data" / "processed"
    raw_root.mkdir(parents=True, exist_ok=True)
    processed_root.mkdir(parents=True, exist_ok=True)
    try:
        previous_manifest = latest_processed_manifest(processed_root)
    except FileNotFoundError:
        previous_manifest = None
    if previous_manifest is not None:
        previous_data, _ = load_processed_snapshot(previous_manifest)
        if previous_data["date"].max() > as_of:
            raise ValueError("Source data is older than the existing processed snapshot; retry later.")

    created_at = datetime.now(timezone.utc)
    snapshot_id = created_at.strftime("%Y%m%dT%H%M%S%fZ")
    raw_dir = raw_root / f"yahoo_finance_{snapshot_id}"
    processed_dir = processed_root / f"market_data_{snapshot_id}"

    parameters = {
        "tickers": list(TICKERS),
        "benchmark": BENCHMARK,
        "start_date": START_DATE,
        "end_date_exclusive": (as_of + pd.Timedelta(days=1)).date().isoformat(),
        "requested_end_date_exclusive": (requested_as_of + pd.Timedelta(days=1)).date().isoformat(),
        "currency": "USD",
        **DOWNLOAD_OPTIONS,
    }
    raw_manifest = {
        "source": "Yahoo Finance via yfinance",
        "snapshot_id": snapshot_id,
        "saved_at_utc": created_at.isoformat(),
        "parameters": parameters,
        "versions": {"pandas": pd.__version__, "yfinance": yf.__version__},
        "assets": [],
    }

    # Stage both snapshots before making their final directories visible. The
    # processed snapshot is published last, so consumers never see a partial run.
    with TemporaryDirectory(prefix=".staging_", dir=raw_root) as raw_temp, TemporaryDirectory(
        prefix=".staging_", dir=processed_root
    ) as processed_temp:
        raw_staging = Path(raw_temp)
        processed_staging = Path(processed_temp)
        for ticker, history in history_by_ticker.items():
            raw_file = raw_staging / f"{ticker}.parquet"
            history.to_parquet(raw_file, index=True)
            saved = pd.read_parquet(raw_file)
            pd.testing.assert_frame_equal(
                history.set_axis(history.index.as_unit("ns"), axis="index"),
                saved.set_axis(saved.index.as_unit("ns"), axis="index"),
            )
            raw_manifest["assets"].append({
                "ticker": ticker,
                "file": raw_file.name,
                "rows": len(history),
                "first_date": history.index[0].isoformat(),
                "last_date": history.index[-1].isoformat(),
                "columns": {column: str(dtype) for column, dtype in history.dtypes.items()},
                "source_index_dtype": str(history.index.dtype),
                "stored_index_dtype": str(saved.index.dtype),
                "sha256": file_sha256(raw_file),
            })

        raw_manifest_file = raw_staging / "manifest.json"
        raw_manifest_file.write_text(json.dumps(raw_manifest, indent=2) + "\n", encoding="utf-8")
        output_file = processed_staging / "market_data.parquet"
        processed.to_parquet(output_file, index=False)
        pd.testing.assert_frame_equal(processed, pd.read_parquet(output_file))

        flags = processed.select_dtypes(include="bool").columns
        processed_manifest = {
            "snapshot_id": snapshot_id,
            "created_at_utc": created_at.isoformat(),
            "as_of": as_of.date().isoformat(),
            "requested_as_of": requested_as_of.date().isoformat(),
            "source_snapshot": raw_dir.name,
            "source_manifest_sha256": file_sha256(raw_manifest_file),
            "calendar": {"name": "XNYS", "version": xcals.__version__},
            "versions": {"pandas": pd.__version__, "numpy": np.__version__},
            "file": output_file.name,
            "sha256": file_sha256(output_file),
            "row_count": len(processed),
            "rows_by_ticker": {ticker: int(count) for ticker, count in rows_by_ticker.items()},
            "flag_counts": {flag: int(processed[flag].sum()) for flag in flags},
            "missing_sessions_by_ticker": {ticker: 0 for ticker in TICKERS},
            "return_definition": "Adj Close percentage change on valid consecutive XNYS sessions",
            "extreme_return_threshold": EXTREME_RETURN_THRESHOLD,
            "adjustment_change_threshold": ADJUSTMENT_CHANGE_THRESHOLD,
            "currency": "USD",
            "columns": {column: str(dtype) for column, dtype in processed.dtypes.items()},
        }
        (processed_staging / "manifest.json").write_text(
            json.dumps(processed_manifest, indent=2) + "\n", encoding="utf-8"
        )
        raw_staging.rename(raw_dir)
        processed_staging.rename(processed_dir)

    print(f"Data as of: {as_of.date()} | {len(processed):,} observations", flush=True)
    print(f"Processed snapshot: {processed_dir.relative_to(project_root)}", flush=True)
    if as_of < requested_as_of:
        print("Yahoo Finance has not yet supplied the latest completed session for all assets.")
    return processed_dir


if __name__ == "__main__":
    refresh_data(Path(__file__).resolve().parents[1])

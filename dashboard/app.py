"""Streamlit entry point for Portfolio Risk Analytics."""

from pathlib import Path
import json
import sys

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data import SCHEDULES, load_dashboard_data, load_demo_data
from dashboard.theme import apply_theme
from dashboard.views.allocation import render_allocation
from dashboard.views.documentation import render_documentation
from dashboard.views.overview import render_overview
from dashboard.views.risk import render_risk
from dashboard.views.stress import render_stress
from src.data_loader import TICKERS, latest_processed_manifest
from src.portfolio import portfolio_allocations
from src.prepare_snapshot import FIXED_SNAPSHOT


st.set_page_config(page_title="Portfolio Risk Analytics", layout="wide")
title_column, theme_column = st.columns([5, 1], vertical_alignment="center")
with title_column:
    st.title("Portfolio Risk Analytics")
with theme_column:
    dark_mode = st.toggle("Dark mode", value=st.context.theme.type == "dark", key="dark_mode")
apply_theme(dark_mode)

market_data_error = None
demo_mode = False
fixed_manifest = PROJECT_ROOT / FIXED_SNAPSHOT
fixed_snapshot = fixed_manifest.is_file()
try:
    try:
        snapshot = fixed_manifest if fixed_snapshot else latest_processed_manifest(PROJECT_ROOT / "data" / "processed")
    except FileNotFoundError:
        snapshot = None
    if snapshot is None:
        returns, price_dates = load_demo_data()
        demo_mode = True
    else:
        returns, price_dates = load_dashboard_data(snapshot)
        metadata = json.loads(snapshot.read_text(encoding="utf-8"))
        demo_mode = metadata["source_snapshot"].startswith("synthetic_")
except (ValueError, OSError) as exc:
    market_data_error = exc

if market_data_error is None:
    data_label = "Synthetic demo data" if demo_mode else ("Fixed historical snapshot" if fixed_snapshot else "Latest verified local snapshot")
    st.caption(f"Portfolio research · USD · {data_label} · Series through {price_dates[-1]:%d %b %Y}")
    if demo_mode:
        st.info("Synthetic demonstration: prices and returns are fictional, independently generated for this portfolio example. Event-window results do not represent actual ETF performance.")
else:
    st.caption("Historical portfolio research · USD · Market data unavailable")

tabs = st.tabs(
    ["Portfolio overview", "Risk analysis", "Allocation lab", "Stress scenarios", "Documentation & methodology"],
    key="dashboard_page", on_change="rerun",
)
overview, risk, allocation, stress, documentation = tabs
if documentation.open:
    # Keep shared analytical widget values while their controls are hidden.
    for key in ("portfolio", "analysis_period", "rebalance", "cost_bps"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    with documentation:
        render_documentation()
    st.stop()

if market_data_error is not None:
    with next(tab for tab in tabs if tab.open):
        st.error(f"Market data is unavailable: {market_data_error}")
        st.code("python -m src.refresh_data", language="bash")
    st.stop()

available_start = returns.index[0].date()
available_end = returns.index[-1].date()
allocations = portfolio_allocations(TICKERS)
active_tab = next(tab for tab in tabs if tab.open)
with active_tab:
    portfolio_column, period_column, schedule_column, cost_column = st.columns([1.55, 1.15, 1, 0.8])
    portfolio = portfolio_column.selectbox(
        "Portfolio", allocations.columns.tolist(), index=2, key="portfolio"
    )

    period_options = {
        "Full history": pd.Timestamp(available_start),
        "2022–latest": pd.Timestamp("2022-01-01"),
        f"{available_end.year} YTD": pd.Timestamp(f"{available_end.year}-01-01"),
        "Custom range": None,
    }
    period = period_column.selectbox(
        "Analysis period", list(period_options), key="analysis_period",
        disabled=stress.open,
        help="Stress scenarios use fixed historical event windows and continuous full-history portfolio weights.",
    )
    rebalance = schedule_column.selectbox(
        "Rebalancing", list(SCHEDULES), index=3, format_func=SCHEDULES.get, key="rebalance"
    )
    cost_bps = cost_column.selectbox(
        "Trading cost", [0, 10], format_func=lambda value: f"{value} bps", key="cost_bps",
        help="Hypothetical cost per dollar bought or sold.",
    )

    if stress.open:
        render_stress(returns, price_dates, portfolio, rebalance, cost_bps)
    else:
        if period == "Custom range":
            selected_range = st.date_input(
                "Trading date range",
                value=st.session_state.get("saved_custom_range", (available_start, available_end)),
                min_value=available_start, max_value=available_end, key="custom_range",
            )
            st.session_state["saved_custom_range"] = selected_range
            if len(selected_range) != 2:
                st.info("Choose both dates to calculate portfolio performance.")
                st.stop()
            start, end = map(pd.Timestamp, selected_range)
        else:
            start, end = period_options[period], pd.Timestamp(available_end)

        selected_returns = returns.loc[start:end]
        if len(selected_returns) < 2:
            st.info("Choose a date range with at least two trading sessions.")
            st.stop()

        # Each selected period starts at the preceding trading session's close.
        first_position = price_dates.get_loc(selected_returns.index[0])
        initial_date = price_dates[first_position - 1]
        if overview.open:
            render_overview(selected_returns, initial_date, portfolio, rebalance, cost_bps, data_source="Synthetic demo data" if demo_mode else "Yahoo Finance")
        elif risk.open:
            render_risk(selected_returns, initial_date, portfolio, rebalance, cost_bps)
        else:
            render_allocation(selected_returns, initial_date, portfolio, rebalance, cost_bps)

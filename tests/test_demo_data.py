import pandas as pd

from dashboard.data import load_demo_data
from src.data_loader import TICKERS
from src.demo_data import generate_demo_market_data


def test_demo_data_is_reproducible_and_valid():
    first = generate_demo_market_data()
    second = generate_demo_market_data()
    pd.testing.assert_frame_equal(first, second)
    assert set(first['ticker']) == set(TICKERS)
    assert first['valid_price_observation'].all()
    assert first['return_unavailable'].eq(first['first_observation']).all()
    assert first['extreme_return'].any()
    assert first['unchanged_close'].any()
    assert first['corporate_action'].any()


def test_demo_panel_requires_no_market_data_requests(monkeypatch):
    def unexpected_download(*args, **kwargs):
        raise AssertionError('The public demo must operate offline.')

    monkeypatch.setattr('yfinance.download', unexpected_download)
    returns, dates = load_demo_data()
    assert tuple(returns.columns) == TICKERS
    assert returns.index.equals(dates[1:])
    assert returns.notna().all().all()
    assert not returns.empty

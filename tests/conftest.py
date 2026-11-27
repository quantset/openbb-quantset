"""A stand-in for the QuantSet API, so the tests run with no network and no key.

Responses in tests/fixtures were recorded from a QuantSet preview server running its sample catalog, or
from SEC filing endpoints. The ones written out below are made up, with round numbers, for datasets
that come from market data vendors.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from openbb_quantset.utils import client

FIXTURES = Path(__file__).parent / "fixtures"

MADE_UP = {
    "intraday": [{"instrument_id": "us:NVDA", "quote_currency": "USD", "ts_utc": "2026-01-05T14:30:00Z", "date_local": "2026-01-05",
                  "open": 100.0, "high": 101.0, "low": 99.5, "close": 100.5, "volume": 1000000.0, "cross_checked": True, "quarantined_days": 0}],
    "estimates": [{"instrument_id": "us:NVDA", "as_of": "2026-01-05", "period_end": "2026-03-31", "period": "Current Quarter",
                   "consensus": 1.0, "recent": 1.1, "analyst_count": 10, "high": 1.2, "low": 0.8, "year_ago": 0.5, "scale_verified": True}],
    "analyst-consensus": [{"instrument_id": "us:NVDA", "symbol": "NVDA", "name": "Example Corp", "quote_currency": "USD", "current_price": 100.0,
                           "target_mean_price": 120.0, "target_median_price": 118.0, "target_high_price": 150.0, "target_low_price": 90.0,
                           "upside_pct": 20.0, "analyst_count": 10, "recommendation_key": "buy", "strong_buy": 2, "buy": 5, "hold": 3, "sell": 0,
                           "strong_sell": 0, "forward_pe": 20.0, "next_earnings_date": "2026-02-20"}],
    "analyst-ratings": [{"instrument_id": "us:NVDA", "date": "2026-01-05", "rank": "Buy", "value_grade": "C", "growth_grade": "A",
                         "momentum_grade": "B", "vgm_grade": "B"}],
    "total-return": [{"instrument_id": "us:AAPL", "symbol": "AAPL", "price_return_pct": 10.0, "total_return_pct": 12.0,
                      "series": [{"date": "2025-01-02", "close": 100.0, "total_return_index": 100.0},
                                 {"date": "2026-01-02", "close": 110.0, "total_return_index": 112.0}]}],
    "historical-valuations": [{"instrument_id": "us:AAPL", "quote_currency": "USD", "date": "2026-01-05", "close": 100.0, "eps_ttm": 5.0,
                               "eps_period_end": "2025-09-30", "eps_filed_at": "2025-11-01", "pe_ttm": 20.0, "status": "available"}],
    "news": [{"title": "Example Corp reports results", "publisher": "Example Wire", "published_at": "2026-01-05T13:00:00Z",
              "url": "https://example.com/story", "related_instrument_ids": ["us:NVDA"]}],
    "kpi-guidance": [{"instrument_id": "us:NVDA", "symbol": "NVDA", "accession_number": "0000000000-26-000001", "filing_date": "2026-01-05",
                      "period": "Q1 2026", "metric_name": "revenue", "low": 90.0, "high": 110.0, "midpoint": 100.0, "unit": "USD millions",
                      "excerpt": "We expect revenue of $90 million to $110 million.", "citation_url": "https://example.com/release"}],
    "institutional-holders": [{"instrument_id": "us:AAPL", "symbol": "AAPL", "issuer_name": "APPLE INC", "cusip": "037833100", "put_call": None,
                               "shares": 1000.0, "market_value_usd": 100000.0, "portfolio_weight_pct": 25.0, "shares_change_qoq": 100.0,
                               "position_change": "increased", "report_date": "2025-12-31", "filing_date": "2026-02-14", "holder": "Example Capital"}],
    "options": [{"instrument_id": "us:NVDA", "underlying_price": 100.0, "expiration_dates": ["2026-01-16"], "selected_expiration": "2026-01-16",
                 "calls": [{"contract_symbol": "NVDA260116C00100000", "strike": 100.0, "last_price": 2.0, "bid": 1.9, "ask": 2.1, "volume": 10,
                            "open_interest": 100, "implied_volatility_pct": 40.0, "in_the_money": False}],
                 "puts": [{"contract_symbol": "NVDA260116P00100000", "strike": 100.0, "last_price": 1.8, "bid": 1.7, "ask": 1.9, "volume": 5,
                           "open_interest": 80, "implied_volatility_pct": 42.0, "in_the_money": False}]}],
}


def body_for(path: str, params: dict) -> dict:
    """The recorded or made-up response for a request."""
    name = path.removeprefix("/api/v1/").replace("/", "-")
    if name == "calendar-corporate-actions":
        name += "-" + (params.get("kind") or "dividends")
    if name in MADE_UP:
        return {"data": MADE_UP[name], "next_cursor": None, "snapshot_id": "test"}
    file = FIXTURES / f"{name}.json"
    if not file.exists():
        raise AssertionError(f"No fixture for {path} ({name})")
    return json.loads(file.read_text())


@pytest.fixture
def api(monkeypatch):
    """Replace the network with fixtures. Returns the list of (path, params) the code asked for."""
    calls: list[tuple[str, dict]] = []

    async def request(path, params, credentials, *, prefer=("us", "global", "index", "crypto")):
        sent = client.clean(params or {})
        calls.append((path, sent))
        return body_for(path, sent)

    monkeypatch.setattr(client, "request", request)
    return calls

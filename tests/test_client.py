"""The request client: symbol resolution, paging, partial failures and error messages."""

from __future__ import annotations

import asyncio

import pytest
from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.utils import helpers
from openbb_core.provider.utils.errors import EmptyDataError, UnauthorizedError

from openbb_quantset.utils import client


class Reply:
    def __init__(self, status, body):
        self.status, self._body = status, body

    async def json(self, content_type=None):
        return self._body


@pytest.fixture
def wire(monkeypatch):
    """Script the HTTP layer: each call pops the next (status, body) and records what was sent."""
    script, sent = [], []

    async def amake_request(url, params=None, headers=None, response_callback=None, **kwargs):
        sent.append({"url": url, "params": dict(params or {}), "headers": headers})
        status, body = script.pop(0)
        return await response_callback(Reply(status, body), None)

    monkeypatch.setattr(helpers, "amake_request", amake_request)
    monkeypatch.delenv("QUANTSET_API_KEY", raising=False)
    monkeypatch.delenv("QUANTSET_BASE_URL", raising=False)
    return script, sent


def test_key_comes_from_credentials_then_environment_then_the_sandbox(monkeypatch):
    monkeypatch.delenv("QUANTSET_API_KEY", raising=False)
    assert client.api_key(None) == client.api_key({}) == "mw_demo"
    monkeypatch.setenv("QUANTSET_API_KEY", "from-env")
    assert client.api_key({}) == "from-env" and client.api_key({"quantset_api_key": "mine"}) == "mine"


def test_a_bare_ticker_with_several_listings_is_retried_with_the_likely_one(wire):
    script, sent = wire
    script += [(422, {"code": "ambiguous_instrument", "detail": "MSFT identifies multiple listings.", "field": "ticker", "candidates": ["us:MSFT"]}),
               (200, {"data": [{"instrument_id": "us:MSFT"}]})]
    rows = asyncio.run(client.rows("/api/v1/quotes", {"tickers": "NVDA,MSFT"}, None))
    assert rows == [{"instrument_id": "us:MSFT"}]
    assert [call["params"]["tickers"] for call in sent] == ["NVDA,MSFT", "NVDA,us:MSFT"]
    assert sent[0]["headers"]["X-API-Key"] == "mw_demo" and sent[0]["url"] == "https://api.quantset.dev/api/v1/quotes"

    script += [(422, {"code": "ambiguous_instrument", "detail": "SPX identifies multiple listings.", "field": "ticker",
                      "candidates": ["us:SPX", "index:SPX"]}), (200, {"data": []})]
    asyncio.run(client.rows("/api/v1/prices", {"ticker": "SPX"}, None, prefer=("index", "us")))
    assert sent[-1]["params"]["ticker"] == "index:SPX", "an index command prefers the index"


def test_cursors_are_followed_until_the_limit(wire):
    script, sent = wire
    script += [(200, {"data": [{"n": 1}, {"n": 2}], "next_cursor": "abc", "snapshot_id": "snap"}),
               (200, {"data": [{"n": 3}, {"n": 4}], "next_cursor": "def", "snapshot_id": "snap"})]
    rows = asyncio.run(client.records("/api/v1/prices", {"ticker": "us:AAPL"}, None, limit=3, page=2))
    assert [row["n"] for row in rows] == [1, 2, 3]
    assert sent[0]["params"] == {"ticker": "us:AAPL", "limit": 2}
    assert sent[1]["params"] == {"ticker": "us:AAPL", "limit": 2, "cursor": "abc", "snapshot_id": "snap"}, "the second page is pinned to the same data"


def test_errors_say_what_to_do(wire):
    script, _ = wire
    script.append((403, {"code": "insufficient_access", "detail": "That listing is outside the sandbox."}))
    with pytest.raises(UnauthorizedError, match="free key from https://quantset.dev/signup"):
        asyncio.run(client.rows("/api/v1/prices", {"ticker": "us:TSLA"}, None))
    script.append((401, {"detail": "Missing or invalid API key"}))
    with pytest.raises(UnauthorizedError, match="quantset_api_key"):
        asyncio.run(client.rows("/api/v1/prices", {"ticker": "us:TSLA"}, {"quantset_api_key": "bad"}))
    script.append((402, {"code": "insufficient_credits", "detail": "This request needs 5 credits."}))
    with pytest.raises(OpenBBError, match="Add credits at https://quantset.dev/pricing"):
        asyncio.run(client.rows("/api/v1/options", {"ticker": "us:NVDA"}, {"quantset_api_key": "mine"}))
    script.append((422, {"code": "unknown_instrument", "detail": "ZZZZQ is not in the instrument catalog."}))
    with pytest.raises(OpenBBError, match="not in the instrument catalog"):
        asyncio.run(client.rows("/api/v1/prices", {"ticker": "ZZZZQ"}, None))
    with pytest.raises(EmptyDataError):
        client.require([], "prices")


def test_one_bad_symbol_does_not_sink_the_rest():
    async def fetch(symbol):
        if symbol == "BAD":
            raise OpenBBError("BAD is not in the instrument catalog.")
        return [{"symbol": symbol}]

    with pytest.warns(UserWarning, match="BAD"):
        assert asyncio.run(client.per_symbol(["AAPL", "BAD"], fetch)) == [{"symbol": "AAPL"}]
    with pytest.raises(OpenBBError):
        asyncio.run(client.per_symbol(["BAD"], fetch))


def test_small_helpers():
    assert client.symbols(" aapl, US:msft ,, global:shel.l") == ["AAPL", "us:MSFT", "global:SHEL.L"]
    assert client.display_symbol({"instrument_id": "us:NVDA"}) == "NVDA" and client.display_symbol({"instrument_id": "global:SHEL.L"}) == "global:SHEL.L"
    assert client.clean({"a": None, "b": True, "c": ["x", "y"], "d": ""}) == {"b": "true", "c": "x,y"}
    assert client.ratio(8.5) == pytest.approx(0.085) and client.ratio(None) is None

"""Dividends and splits, for one company or the whole market."""

from __future__ import annotations

from openbb_core.provider.standard_models.calendar_dividend import CalendarDividendData, CalendarDividendQueryParams
from openbb_core.provider.standard_models.calendar_splits import CalendarSplitsData, CalendarSplitsQueryParams
from openbb_core.provider.standard_models.historical_dividends import HistoricalDividendsData, HistoricalDividendsQueryParams
from openbb_core.provider.standard_models.historical_splits import HistoricalSplitsData, HistoricalSplitsQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, make_fetcher


async def _actions(kind: str, credentials, *, ticker=None, start=None, end=None, limit=None, min_cap=None) -> list[dict]:
    rows = await client.records("/api/v1/calendar/corporate-actions", {"ticker": ticker, "kind": kind, "start": start, "end": end,
                                                                     "min_market_cap_b": min_cap}, credentials, limit=limit)
    return [{**row, "symbol": client.display_symbol(row)} for row in rows]


def _split(row: dict) -> dict:
    top, bottom = row.get("to_factor"), row.get("for_factor")
    ratio = f"{top:g}:{bottom:g}" if top is not None and bottom is not None else None
    return {**row, "date": row.get("ex_date"), "numerator": top, "denominator": bottom, "split_ratio": ratio}


class QuantsetHistoricalDividendsQueryParams(HistoricalDividendsQueryParams):
    """QuantSet cash dividend history.

    Source: https://quantset.dev/docs/api/calendar-corporate-actions
    """

    __json_schema_extra__ = MULTI


class QuantsetHistoricalDividendsData(HistoricalDividendsData):
    """QuantSet cash dividend, per share, on its ex-dividend date."""

    __alias_dict__ = {"ex_dividend_date": "ex_date"}


async def _dividends(query, credentials) -> list[dict]:
    async def one(symbol: str) -> list[dict]:
        return await _actions("dividends", credentials, ticker=symbol, start=query.start_date, end=query.end_date)

    rows = await client.per_symbol(client.symbols(query.symbol), one)
    return client.require([row for row in rows if row.get("amount") is not None], "dividends")


QuantsetHistoricalDividendsFetcher = make_fetcher(
    "QuantsetHistoricalDividendsFetcher", QuantsetHistoricalDividendsQueryParams, QuantsetHistoricalDividendsData, _dividends,
    doc="Every cash dividend a company has paid.")


class QuantsetHistoricalSplitsQueryParams(HistoricalSplitsQueryParams):
    """QuantSet stock split history.

    Source: https://quantset.dev/docs/api/calendar-corporate-actions
    """


class QuantsetHistoricalSplitsData(HistoricalSplitsData):
    """QuantSet stock split."""

    symbol: str | None = Field(default=None, description="Symbol of the company.")


async def _splits(query, credentials) -> list[dict]:
    rows = await _actions("splits", credentials, ticker=client.symbols(query.symbol)[0])
    return client.require([_split(row) for row in rows], "splits")


QuantsetHistoricalSplitsFetcher = make_fetcher(
    "QuantsetHistoricalSplitsFetcher", QuantsetHistoricalSplitsQueryParams, QuantsetHistoricalSplitsData, _splits,
    doc="Every split a company has made.")


class QuantsetCalendarDividendQueryParams(CalendarDividendQueryParams):
    """QuantSet dividend calendar for the whole market.

    Source: https://quantset.dev/docs/api/calendar-corporate-actions
    """

    min_market_cap: float | None = Field(default=None, description="Smallest market capitalization, in billions of US dollars.")
    limit: int = Field(default=500, description="Maximum number of rows.")


class QuantsetCalendarDividendData(CalendarDividendData):
    """QuantSet upcoming or past dividend."""

    __alias_dict__ = {"ex_dividend_date": "ex_date"}


async def _dividend_calendar(query, credentials) -> list[dict]:
    rows = await _actions("dividends", credentials, start=query.start_date, end=query.end_date, limit=query.limit, min_cap=query.min_market_cap)
    return client.require(rows, "dividends")


QuantsetCalendarDividendFetcher = make_fetcher(
    "QuantsetCalendarDividendFetcher", QuantsetCalendarDividendQueryParams, QuantsetCalendarDividendData, _dividend_calendar,
    doc="Which companies go ex-dividend, and for how much.")


class QuantsetCalendarSplitsQueryParams(CalendarSplitsQueryParams):
    """QuantSet split calendar for the whole market.

    Source: https://quantset.dev/docs/api/calendar-corporate-actions
    """

    limit: int = Field(default=500, description="Maximum number of rows.")


class QuantsetCalendarSplitsData(CalendarSplitsData):
    """QuantSet upcoming or past split."""

    name: str | None = Field(default=None, description="Name of the company.")
    split_ratio: str | None = Field(default=None, description="The split written as new shares to old shares.")


async def _split_calendar(query, credentials) -> list[dict]:
    rows = await _actions("splits", credentials, start=query.start_date, end=query.end_date, limit=query.limit)
    return client.require([_split(row) for row in rows if row.get("to_factor") is not None and row.get("for_factor") is not None], "splits")


QuantsetCalendarSplitsFetcher = make_fetcher(
    "QuantsetCalendarSplitsFetcher", QuantsetCalendarSplitsQueryParams, QuantsetCalendarSplitsData, _split_calendar,
    doc="Which companies split their stock, and by how much.")

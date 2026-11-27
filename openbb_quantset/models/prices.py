"""Prices: daily and hourly history for stocks, ETFs, indices, crypto and currencies, plus quotes."""

from __future__ import annotations

from datetime import date as dateType
from typing import Literal

from openbb_core.provider.standard_models.crypto_historical import CryptoHistoricalData, CryptoHistoricalQueryParams
from openbb_core.provider.standard_models.currency_historical import CurrencyHistoricalData, CurrencyHistoricalQueryParams
from openbb_core.provider.standard_models.equity_historical import EquityHistoricalData, EquityHistoricalQueryParams
from openbb_core.provider.standard_models.equity_quote import EquityQuoteData, EquityQuoteQueryParams
from openbb_core.provider.standard_models.historical_market_cap import (
    HistoricalMarketCapData,
    HistoricalMarketCapQueryParams,
)
from openbb_core.provider.standard_models.index_historical import IndexHistoricalData, IndexHistoricalQueryParams
from openbb_core.provider.standard_models.market_snapshots import MarketSnapshotsData, MarketSnapshotsQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher


async def history(query, credentials, namespace: str | None = None, prefer=("us", "global", "index", "crypto")) -> list[dict]:
    """Daily or hourly bars for each symbol, tagged with the symbol the user asked for."""
    hourly = getattr(query, "interval", "1d") == "1h"
    path = "/api/v1/intraday" if hourly else "/api/v1/prices"
    params = {"start": query.start_date, "end": query.end_date}
    if not hourly and getattr(query, "adjustment", None) == "comparable":
        params["basis"] = "comparable"

    async def one(symbol: str) -> list[dict]:
        if namespace == "crypto":
            symbol = symbol.replace("-", "").replace("/", "")  # BTC-USDT and BTC/USDT are the pair BTCUSDT
        ticker = client.in_namespace(symbol, namespace)
        rows = await client.records(path, {"ticker": ticker, **params}, credentials,
                                    limit=getattr(query, "limit", None), page=client.PAGE["prices"], prefer=prefer)
        for row in rows:
            row["symbol"] = client.display_symbol(row) or symbol
            if hourly:
                row["date"] = row.pop("ts_utc", None)
            elif row.get("change_pct") is not None:
                row["change_percent"] = client.ratio(row["change_pct"])
        return rows

    return client.require(await client.per_symbol(client.symbols(query.symbol), one), "prices")


class QuantsetEquityHistoricalQueryParams(EquityHistoricalQueryParams):
    """QuantSet daily and hourly price history.

    Source: https://quantset.dev/docs/api/prices
    """

    __json_schema_extra__ = {**MULTI, "interval": {"choices": ["1h", "1d"]}}

    interval: Literal["1h", "1d"] = Field(default="1d", description="Bar size. Daily bars go back decades; hourly bars are recent.")
    adjustment: Literal["raw", "comparable"] = Field(
        default="raw",
        description="raw returns every bar. comparable starts at the latest split or unit change, so the series has one basis.",
    )
    limit: int | None = Field(default=None, description="Stop after this many rows per symbol. All rows by default.")


class QuantsetEquityHistoricalData(EquityHistoricalData):
    """QuantSet price history. Each daily bar carries the observed close and both adjusted closes."""

    symbol: str | None = Field(default=None, description="Symbol of the listing.")
    adj_close: float | None = Field(default=None, description="Close adjusted for splits and cash dividends.")
    split_adj_close: float | None = Field(default=None, description="Close adjusted for splits only.")
    change_percent: float | None = Field(
        default=None, description="Change from the previous close, as a normalized percent.",
        json_schema_extra=PERCENT,
    )
    dollar_volume: float | None = Field(default=None, description="Value traded, in the quote currency.")
    market_cap: float | None = Field(default=None, description="Market capitalization on the day, in the quote currency.")
    shares_outstanding: float | None = Field(default=None, description="Shares outstanding used for the market cap.")
    quote_currency: str | None = Field(default=None, description="Currency the prices are quoted in.")
    adjusted_as_of: dateType | None = Field(default=None, description="Date the adjusted closes were last computed.")


async def _equity_historical_rows(query, credentials) -> list[dict]:
    return await history(query, credentials)


def _equity_historical_shape(query, data: list[dict]) -> list[dict]:
    return [row for row in sorted(data, key=lambda row: (str(row["date"]), row["symbol"]))]


QuantsetEquityHistoricalFetcher = make_fetcher(
    "QuantsetEquityHistoricalFetcher", QuantsetEquityHistoricalQueryParams, QuantsetEquityHistoricalData, _equity_historical_rows, _equity_historical_shape,
    doc="Daily and hourly prices for stocks and ETFs in 67 countries.")


class QuantsetIndexHistoricalQueryParams(IndexHistoricalQueryParams):
    """QuantSet index history, for example SPX.

    Source: https://quantset.dev/docs/api/prices
    """

    __json_schema_extra__ = MULTI

    limit: int | None = Field(default=None, description="Stop after this many rows per symbol. All rows by default.")


class QuantsetIndexHistoricalData(IndexHistoricalData):
    """QuantSet index history."""

    change_percent: float | None = Field(
        default=None, description="Change from the previous close, as a normalized percent.",
        json_schema_extra=PERCENT,
    )


async def _index_historical_rows(query, credentials) -> list[dict]:
    rows = await history(query, credentials, namespace="index", prefer=("index", "us", "global"))
    for row in rows:
        row["symbol"] = str(row["symbol"]).removeprefix("index:")
    return rows


def _index_historical_shape(query, data: list[dict]) -> list[dict]:
    return [row for row in sorted(data, key=lambda row: (str(row["date"]), row["symbol"]))]


QuantsetIndexHistoricalFetcher = make_fetcher(
    "QuantsetIndexHistoricalFetcher", QuantsetIndexHistoricalQueryParams, QuantsetIndexHistoricalData, _index_historical_rows, _index_historical_shape,
    doc="Daily levels for published market indices.")


class QuantsetCryptoHistoricalQueryParams(CryptoHistoricalQueryParams):
    """QuantSet crypto history. Pairs are written like BTCUSDT.

    Source: https://quantset.dev/docs/api/prices
    """

    __json_schema_extra__ = {**MULTI, "interval": {"choices": ["1h", "1d"]}}

    interval: Literal["1h", "1d"] = Field(default="1d", description="Bar size.")
    limit: int | None = Field(default=None, description="Stop after this many rows per symbol. All rows by default.")


class QuantsetCryptoHistoricalData(CryptoHistoricalData):
    """QuantSet crypto history. Volume is in units of the base asset."""

    symbol: str | None = Field(default=None, description="The trading pair.")
    quote_currency: str | None = Field(default=None, description="The asset the pair is priced in.")


async def _crypto_historical_rows(query, credentials) -> list[dict]:
    rows = await history(query, credentials, namespace="crypto", prefer=("crypto",))
    for row in rows:
        row["symbol"] = str(row["symbol"]).removeprefix("crypto:")
    return rows


def _crypto_historical_shape(query, data: list[dict]) -> list[dict]:
    return [row for row in sorted(data, key=lambda row: (str(row["date"]), row["symbol"]))]


QuantsetCryptoHistoricalFetcher = make_fetcher(
    "QuantsetCryptoHistoricalFetcher", QuantsetCryptoHistoricalQueryParams, QuantsetCryptoHistoricalData, _crypto_historical_rows, _crypto_historical_shape,
    doc="Daily and hourly bars for 734 spot crypto pairs.")


class QuantsetCurrencyHistoricalQueryParams(CurrencyHistoricalQueryParams):
    """QuantSet daily reference rates against the US dollar. Write a pair like EURUSD, or just EUR.

    Source: https://quantset.dev/docs/api/fx-rates
    """

    __json_schema_extra__ = MULTI


class QuantsetCurrencyHistoricalData(CurrencyHistoricalData):
    """QuantSet reference rate: US dollars per one unit of the currency, once a day."""

    symbol: str | None = Field(default=None, description="The currency pair, for example EURUSD.")


async def _currency_historical_rows(query, credentials) -> list[dict]:
    bases = []
    for item in client.symbols(query.symbol):
        code = item.replace("-", "").replace("/", "").replace("=X", "")
        if len(code) == 6 and not code.endswith("USD"):
            raise ValueError(f"{item}: QuantSet quotes each currency against the US dollar. Use {code[:3]}USD.")
        bases.append(code[:3])
    rows = await client.records("/api/v1/fx/rates", {"base_currency": ",".join(dict.fromkeys(bases)),
                                                   "start": query.start_date, "end": query.end_date},
                                credentials, page=10000)
    return client.require(rows, "exchange rates")


def _currency_historical_shape(query, data: list[dict]) -> list[dict]:
    rows = [{"date": row["date"], "close": row["usd_per_unit"], "symbol": f'{row["base_currency"]}{row["quote_currency"]}'} for row in data]
    return [row for row in sorted(rows, key=lambda row: (str(row["date"]), row["symbol"]))]


QuantsetCurrencyHistoricalFetcher = make_fetcher(
    "QuantsetCurrencyHistoricalFetcher", QuantsetCurrencyHistoricalQueryParams, QuantsetCurrencyHistoricalData, _currency_historical_rows, _currency_historical_shape,
    doc="Daily US dollar reference rates for 42 currencies.")


class QuantsetEquityQuoteQueryParams(EquityQuoteQueryParams):
    """QuantSet latest daily quote for up to 100 symbols in one request.

    Source: https://quantset.dev/docs/api/quotes
    """

    __json_schema_extra__ = MULTI


class QuantsetEquityQuoteData(EquityQuoteData):
    """QuantSet latest quote: the most recent daily bar for each listing."""

    __alias_dict__ = {"last_price": "close_price", "currency": "quote_currency"}

    date: dateType | None = Field(default=None, description="Trading day of the quote.")
    currency: str | None = Field(default=None, description="Currency the prices are quoted in.")
    market_cap: float | None = Field(default=None, description="Market capitalization, in the quote currency.")
    adj_close: float | None = Field(default=None, description="Close adjusted for splits and cash dividends.")


async def _equity_quote_rows(query, credentials) -> list[dict]:
    items = client.symbols(query.symbol)
    batches = [items[start:start + 100] for start in range(0, len(items), 100)]

    async def batch(group: list[str]) -> list[dict]:
        return await client.rows("/api/v1/quotes", {"tickers": ",".join(group)}, credentials)

    rows: list[dict] = []
    for group in batches:
        rows.extend(await batch(group))
    return client.require(rows, "quotes")


def _equity_quote_shape(query, data: list[dict]) -> list[dict]:
    out = []
    for row in data:
        out.append({
            **row, "symbol": client.display_symbol(row), "close_price": row.get("close"),
            "change_percent": client.ratio(row.get("change_pct")),
        })
    return out


QuantsetEquityQuoteFetcher = make_fetcher(
    "QuantsetEquityQuoteFetcher", QuantsetEquityQuoteQueryParams, QuantsetEquityQuoteData, _equity_quote_rows, _equity_quote_shape,
    doc="Latest quotes for stocks, ETFs, indices and crypto pairs.")


class QuantsetMarketSnapshotsQueryParams(MarketSnapshotsQueryParams):
    """QuantSet whole-market snapshot: every listing's latest price in one request.

    Source: https://quantset.dev/docs/api/quotes-market-snapshot
    """

    market: Literal["us", "global"] = Field(default="us", description="US listings, or listings outside the US.")
    asset_type: Literal["stock", "etf"] | None = Field(default=None, description="Stocks only or ETFs only. Both by default.")
    country: str | None = Field(default=None, description="Limit to one country, for example Japan.")
    limit: int = Field(default=5000, description="Maximum number of listings, up to 20,000.")


class QuantsetMarketSnapshotsData(MarketSnapshotsData):
    """QuantSet market snapshot row."""

    __alias_dict__ = {"close": "price"}

    date: dateType | None = Field(default=None, description="Trading day of the price.")
    asset_type: str | None = Field(default=None, description="stock or etf.")
    sector: str | None = Field(default=None, description="Sector of the company.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")
    pe_ratio: float | None = Field(default=None, description="Price to trailing twelve-month earnings.")


async def _market_snapshots_rows(query, credentials) -> list[dict]:
    rows = await client.records("/api/v1/quotes/market-snapshot", {"namespace": query.market, "asset_type": query.asset_type,
                                                                 "country": query.country}, credentials,
                                limit=query.limit, page=20000)
    return client.require(rows, "listings")


def _market_snapshots_shape(query, data: list[dict]) -> list[dict]:
    out = []
    for row in data:
        cap = row.get("market_cap_b")
        out.append({
            **row, "symbol": client.display_symbol(row), "change_percent": client.ratio(row.get("change_1d_pct")),
            "market_cap": None if cap is None else cap * 1e9, "pe_ratio": row.get("pe_ttm"),
        })
    return out


QuantsetMarketSnapshotsFetcher = make_fetcher(
    "QuantsetMarketSnapshotsFetcher", QuantsetMarketSnapshotsQueryParams, QuantsetMarketSnapshotsData, _market_snapshots_rows, _market_snapshots_shape,
    doc="The latest price for every listing in a market.")


class QuantsetHistoricalMarketCapQueryParams(HistoricalMarketCapQueryParams):
    """QuantSet daily market capitalization history.

    Source: https://quantset.dev/docs/api/prices
    """

    __json_schema_extra__ = MULTI


class QuantsetHistoricalMarketCapData(HistoricalMarketCapData):
    """QuantSet market capitalization on each trading day, in the quote currency."""

    shares_outstanding: float | None = Field(default=None, description="Shares outstanding used for the market cap.")
    currency: str | None = Field(default=None, description="Currency of the market cap.")


async def _historical_market_cap_rows(query, credentials) -> list[dict]:
    return await history(query, credentials)


def _historical_market_cap_shape(query, data: list[dict]) -> list[dict]:
    rows = [{"date": row["date"], "symbol": row["symbol"], "market_cap": row["market_cap"],
             "shares_outstanding": row.get("shares_outstanding"), "currency": row.get("quote_currency")}
            for row in data if row.get("market_cap") is not None]
    client.require(rows, "market capitalization")
    return [row for row in sorted(rows, key=lambda row: (str(row["date"]), row["symbol"]))]


QuantsetHistoricalMarketCapFetcher = make_fetcher(
    "QuantsetHistoricalMarketCapFetcher", QuantsetHistoricalMarketCapQueryParams, QuantsetHistoricalMarketCapData, _historical_market_cap_rows, _historical_market_cap_shape,
    doc="Market capitalization by day.")

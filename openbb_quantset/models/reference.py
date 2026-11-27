"""Finding and describing listings: search, company profile, peers and the screener."""

from __future__ import annotations

from datetime import date as dateType
from typing import Literal

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.standard_models.crypto_search import CryptoSearchData, CryptoSearchQueryParams
from openbb_core.provider.standard_models.equity_info import EquityInfoData, EquityInfoQueryParams
from openbb_core.provider.standard_models.equity_peers import EquityPeersData, EquityPeersQueryParams
from openbb_core.provider.standard_models.equity_screener import EquityScreenerData, EquityScreenerQueryParams
from openbb_core.provider.standard_models.equity_search import EquitySearchData, EquitySearchQueryParams
from openbb_core.provider.standard_models.etf_search import EtfSearchData, EtfSearchQueryParams
from openbb_core.provider.standard_models.recent_performance import RecentPerformanceData, RecentPerformanceQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher


def _billions(value):
    return None if value is None else value * 1e9


SNAPSHOT_RATIOS = {
    "gross_margin": "gross_margin_pct", "operating_margin": "operating_margin_pct", "net_margin": "net_margin_pct",
    "fcf_margin": "fcf_margin_pct", "return_on_equity": "roe_pct", "return_on_invested_capital": "roic_pct",
    "revenue_growth": "rev_growth_yoy_pct", "eps_growth": "eps_growth_yoy_pct", "fcf_yield": "fcf_yield_pct",
    "dividend_yield": "dividend_yield_pct", "change_1d": "change_1d_pct", "change_1w": "change_5d_pct",
    "change_1m": "change_1m_pct", "change_6m": "change_6m_pct", "change_1y": "change_1y_pct", "change_ytd": "ytd_pct",
    "total_return_1y": "total_return_1y_pct",
}


def _listing(row: dict) -> dict:
    """A listing or snapshot row under OpenBB's names, with percents as fractions and billions as units."""
    out = {
        **row, "symbol": client.display_symbol(row), "market_cap": _billions(row.get("market_cap_b")),
        "enterprise_value": _billions(row.get("enterprise_value_b")), "pe_ratio": row.get("pe_ttm"),
        "currency": row.get("quote_currency"), "price": row.get("usd_price", row.get("price")),
        "sector": row.get("gics_sector") or row.get("sector"), "year_high": row.get("high_52w"), "year_low": row.get("low_52w"),
        "rsi_14": row.get("rsi14"),
    }
    for name, source in SNAPSHOT_RATIOS.items():
        out[name] = client.ratio(row.get(source))
    return out


def _pct(text: str):
    return Field(default=None, description=text + ", as a normalized percent.", json_schema_extra=PERCENT)


class SnapshotFields(Data):
    """Valuation, profitability, growth and trend figures from the latest company snapshot."""

    price: float | None = Field(default=None, description="Latest price in US dollars.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")
    enterprise_value: float | None = Field(default=None, description="Enterprise value in US dollars.")
    pe_ratio: float | None = Field(default=None, description="Price to trailing twelve-month earnings.")
    pe_forward: float | None = Field(default=None, description="Price to forward earnings.")
    pb_ratio: float | None = Field(default=None, description="Price to book.")
    ev_to_ebitda: float | None = Field(default=None, description="Enterprise value to EBITDA.")
    ev_to_fcf: float | None = Field(default=None, description="Enterprise value to free cash flow.")
    net_debt_to_ebitda: float | None = Field(default=None, description="Net debt to EBITDA.")
    revenue_ttm: float | None = Field(default=None, description="Revenue over the trailing twelve months.")
    net_income_ttm: float | None = Field(default=None, description="Net income over the trailing twelve months.")
    eps_ttm: float | None = Field(default=None, description="Earnings per share over the trailing twelve months.")
    free_cash_flow: float | None = Field(default=None, description="Free cash flow for the latest fiscal year.")
    gross_margin: float | None = _pct("Gross margin")
    operating_margin: float | None = _pct("Operating margin")
    net_margin: float | None = _pct("Net margin")
    fcf_margin: float | None = _pct("Free cash flow margin")
    return_on_equity: float | None = _pct("Return on equity")
    return_on_invested_capital: float | None = _pct("Return on invested capital")
    revenue_growth: float | None = _pct("Revenue growth year over year")
    eps_growth: float | None = _pct("Earnings per share growth year over year")
    fcf_yield: float | None = _pct("Free cash flow yield")
    dividend_yield: float | None = _pct("Dividend yield")
    debt_to_equity: float | None = Field(default=None, description="Debt divided by equity.")
    current_ratio: float | None = Field(default=None, description="Current assets divided by current liabilities.")
    beta: float | None = Field(default=None, description="Beta against the market.")
    rsi_14: float | None = Field(default=None, description="14-day relative strength index.")
    sma_50: float | None = Field(default=None, description="50-day simple moving average.")
    sma_200: float | None = Field(default=None, description="200-day simple moving average.")
    year_high: float | None = Field(default=None, description="52-week high.")
    year_low: float | None = Field(default=None, description="52-week low.")
    change_1y: float | None = _pct("One-year price change")
    analyst_rank: str | None = Field(default=None, description="Consensus analyst rank.")


# --- search ---------------------------------------------------------------------------------------

class QuantsetEquitySearchQueryParams(EquitySearchQueryParams):
    """QuantSet instrument search across US and international listings.

    Source: https://quantset.dev/docs/api/instruments
    """

    market: Literal["us", "global"] | None = Field(default=None, description="US listings only, or listings outside the US only.")
    country: str | None = Field(default=None, description="Limit to one country, for example Japan.")
    exchange: str | None = Field(default=None, description="Limit to one exchange.")
    sector: str | None = Field(default=None, description="Limit to one sector.")
    asset_type: Literal["stock", "etf"] | None = Field(default="stock", description="stock, etf, or None for both.")
    limit: int = Field(default=100, description="Maximum number of results, up to 1,000 per page.")


class QuantsetEquitySearchData(EquitySearchData):
    """QuantSet search result."""

    instrument_id: str | None = Field(default=None, description="QuantSet's ID for the listing, for example us:NVDA.")
    exchange: str | None = Field(default=None, description="Exchange the listing trades on.")
    country: str | None = Field(default=None, description="Country of the listing.")
    asset_type: str | None = Field(default=None, description="stock or etf.")
    currency: str | None = Field(default=None, description="Currency the listing is quoted in.")
    sector: str | None = Field(default=None, description="Sector of the company.")
    industry: str | None = Field(default=None, description="Industry of the company.")
    cik: str | None = Field(default=None, description="SEC Central Index Key, for SEC registrants.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")
    is_active: bool | None = Field(default=None, description="False for a delisted listing.")


async def _search(query, credentials, **fixed) -> list[dict]:
    text = getattr(query, "query", None) or None
    params = {"q": text, "namespace": getattr(query, "market", None), "country": getattr(query, "country", None),
              "exchange": getattr(query, "exchange", None), "sector": getattr(query, "sector", None),
              "asset_type": getattr(query, "asset_type", None), **fixed}
    rows = await client.records("/api/v1/instruments", params, credentials, limit=query.limit)
    return client.require([_listing(row) for row in rows], "listings")


async def _equity_search(query, credentials):
    return await _search(query, credentials)


QuantsetEquitySearchFetcher = make_fetcher(
    "QuantsetEquitySearchFetcher", QuantsetEquitySearchQueryParams, QuantsetEquitySearchData, _equity_search,
    doc="Search stocks and ETFs by name or ticker across 67 countries.")


class QuantsetEtfSearchQueryParams(EtfSearchQueryParams):
    """QuantSet ETF search.

    Source: https://quantset.dev/docs/api/instruments
    """

    country: str | None = Field(default=None, description="Limit to one country.")
    limit: int = Field(default=100, description="Maximum number of results, up to 1,000 per page.")


class QuantsetEtfSearchData(EtfSearchData):
    """QuantSet ETF search result."""

    instrument_id: str | None = Field(default=None, description="QuantSet's ID for the fund, for example us:IVV.")
    exchange: str | None = Field(default=None, description="Exchange the fund trades on.")
    country: str | None = Field(default=None, description="Country of the listing.")
    currency: str | None = Field(default=None, description="Currency the fund is quoted in.")
    fund_category: str | None = Field(default=None, description="Category of the fund.")
    benchmark_index: str | None = Field(default=None, description="Index the fund tracks.")
    expense_ratio_pct: float | None = Field(default=None, description="Annual expense ratio, in percent.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")


async def _etf_search(query, credentials):
    return await _search(query, credentials, asset_type="etf")


QuantsetEtfSearchFetcher = make_fetcher(
    "QuantsetEtfSearchFetcher", QuantsetEtfSearchQueryParams, QuantsetEtfSearchData, _etf_search,
    doc="Search the ETF catalog.")


class QuantsetCryptoSearchQueryParams(CryptoSearchQueryParams):
    """QuantSet crypto pair search.

    Source: https://quantset.dev/docs/api/instruments
    """

    limit: int = Field(default=100, description="Maximum number of results, up to 1,000 per page.")


class QuantsetCryptoSearchData(CryptoSearchData):
    """QuantSet crypto pair."""

    base_asset: str | None = Field(default=None, description="The asset being priced.")
    quote_asset: str | None = Field(default=None, description="The asset it is priced in.")
    latest_close: float | None = Field(default=None, description="Most recent daily close.")


async def _crypto_search(query, credentials):
    rows = await client.records("/api/v1/instruments", {"q": query.query or None, "namespace": "crypto"}, credentials, limit=query.limit)
    return client.require([{**row, "symbol": row.get("symbol") or str(row.get("instrument_id", "")).removeprefix("crypto:")} for row in rows], "pairs")


QuantsetCryptoSearchFetcher = make_fetcher(
    "QuantsetCryptoSearchFetcher", QuantsetCryptoSearchQueryParams, QuantsetCryptoSearchData, _crypto_search,
    doc="Search spot crypto trading pairs.")


# --- company profile ------------------------------------------------------------------------------

class QuantsetEquityInfoQueryParams(EquityInfoQueryParams):
    """QuantSet company profile and latest snapshot.

    Source: https://quantset.dev/docs/api/snapshots
    """

    __json_schema_extra__ = MULTI


class QuantsetEquityInfoData(SnapshotFields, EquityInfoData):
    """QuantSet company profile, with the latest price, valuation and profitability beside it."""

    __alias_dict__ = {"stock_exchange": "exchange", "hq_country": "country", "industry_category": "industry",
                      "last_stock_price_date": "latest_date"}

    instrument_id: str | None = Field(default=None, description="QuantSet's ID for the listing.")
    asset_type: str | None = Field(default=None, description="stock or etf.")
    currency: str | None = Field(default=None, description="Currency the listing is quoted in.")
    is_active: bool | None = Field(default=None, description="False for a delisted listing.")


async def _info(query, credentials):
    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/snapshots", {"ticker": symbol}, credentials)

    rows = await client.per_symbol(client.symbols(query.symbol), one)
    return client.require([{**_listing(row), "price": row.get("price"), "sic": row.get("sic")} for row in rows], "company profile")


QuantsetEquityInfoFetcher = make_fetcher(
    "QuantsetEquityInfoFetcher", QuantsetEquityInfoQueryParams, QuantsetEquityInfoData, _info,
    doc="Company identity, sector, and the latest price and market cap.")


# --- peers -----------------------------------------------------------------------------------------

class QuantsetEquityPeersQueryParams(EquityPeersQueryParams):
    """QuantSet industry peers with comparison metrics.

    Source: https://quantset.dev/docs/api/peers
    """

    limit: int = Field(default=10, description="Maximum number of peers.")


class QuantsetEquityPeersData(EquityPeersData):
    """One peer company, with the figures used to compare it."""

    name: str | None = Field(default=None, description="Name of the peer.")
    peer_group: str | None = Field(default=None, description="The group the peers were drawn from.")
    industry: str | None = Field(default=None, description="Industry of the peer.")
    price: float | None = Field(default=None, description="Latest price in US dollars.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")
    pe_ratio: float | None = Field(default=None, description="Price to trailing twelve-month earnings.")
    pe_forward: float | None = Field(default=None, description="Price to forward earnings.")
    change_1y: float | None = Field(default=None, description="One-year price change, as a normalized percent.", json_schema_extra=PERCENT)
    revenue_growth: float | None = Field(default=None, description="Revenue growth year over year, as a normalized percent.", json_schema_extra=PERCENT)
    net_margin: float | None = Field(default=None, description="Net profit margin, as a normalized percent.", json_schema_extra=PERCENT)
    return_on_equity: float | None = Field(default=None, description="Return on equity, as a normalized percent.", json_schema_extra=PERCENT)
    fcf_yield: float | None = Field(default=None, description="Free cash flow yield, as a normalized percent.", json_schema_extra=PERCENT)
    dividend_yield: float | None = Field(default=None, description="Dividend yield, as a normalized percent.", json_schema_extra=PERCENT)


async def _peers(query, credentials):
    rows = await client.rows("/api/v1/peers", {"ticker": client.symbols(query.symbol)[0], "limit": query.limit}, credentials)
    return client.require([{**_listing(row), "price": row.get("price")} for row in rows], "peers")


QuantsetEquityPeersFetcher = make_fetcher(
    "QuantsetEquityPeersFetcher", QuantsetEquityPeersQueryParams, QuantsetEquityPeersData, _peers,
    doc="Companies in the same industry, with valuation, growth and margin beside each.")


# --- screener --------------------------------------------------------------------------------------

class QuantsetEquityScreenerQueryParams(EquityScreenerQueryParams):
    """QuantSet stock screener. Every filter is optional, and percent filters are written in percent (20 means 20%).

    Source: https://quantset.dev/docs/api/screener
    """

    market: Literal["us", "global"] | None = Field(default=None, description="US listings only, or listings outside the US only.")
    country: str | None = Field(default=None, description="Limit to one country.")
    exchange: str | None = Field(default=None, description="Limit to one exchange.")
    sector: str | None = Field(default=None, description="Limit to one sector.")
    min_market_cap: float | None = Field(default=None, description="Smallest market capitalization, in billions of US dollars.")
    max_pe: float | None = Field(default=None, description="Largest trailing price to earnings.")
    max_pe_forward: float | None = Field(default=None, description="Largest forward price to earnings.")
    max_pb: float | None = Field(default=None, description="Largest price to book.")
    max_ev_to_ebitda: float | None = Field(default=None, description="Largest enterprise value to EBITDA.")
    max_ev_to_fcf: float | None = Field(default=None, description="Largest enterprise value to free cash flow.")
    max_net_debt_to_ebitda: float | None = Field(default=None, description="Largest net debt to EBITDA.")
    max_debt_to_equity: float | None = Field(default=None, description="Largest debt to equity.")
    min_revenue_growth: float | None = Field(default=None, description="Smallest revenue growth year over year, in percent.")
    min_roic: float | None = Field(default=None, description="Smallest return on invested capital, in percent.")
    min_roe: float | None = Field(default=None, description="Smallest return on equity, in percent.")
    min_net_margin: float | None = Field(default=None, description="Smallest net margin, in percent.")
    min_fcf_margin: float | None = Field(default=None, description="Smallest free cash flow margin, in percent.")
    min_dividend_yield: float | None = Field(default=None, description="Smallest dividend yield, in percent.")
    as_of: dateType | None = Field(default=None, description="Screen the market as it stood on this date.")
    sort_by: str = Field(default="market_cap_b", description="Field to sort by.")
    sort_dir: Literal["asc", "desc"] = Field(default="desc", description="Sort direction.")
    limit: int = Field(default=50, description="Maximum number of results, up to 1,000 per page.")


class QuantsetEquityScreenerData(SnapshotFields, EquityScreenerData):
    """One company that passed the screen, with its valuation, profitability, growth and trend."""

    instrument_id: str | None = Field(default=None, description="QuantSet's ID for the listing.")
    exchange: str | None = Field(default=None, description="Exchange the listing trades on.")
    country: str | None = Field(default=None, description="Country of the listing.")
    sector: str | None = Field(default=None, description="Sector of the company.")
    industry: str | None = Field(default=None, description="Industry of the company.")


async def _screen(query, credentials):
    params = {
        "namespace": query.market, "country": query.country, "exchange": query.exchange, "sector": query.sector,
        "min_market_cap_b": query.min_market_cap, "max_pe_ttm": query.max_pe, "max_pe_forward": query.max_pe_forward,
        "max_pb_ratio": query.max_pb, "max_ev_to_ebitda": query.max_ev_to_ebitda, "max_ev_to_fcf": query.max_ev_to_fcf,
        "max_net_debt_to_ebitda": query.max_net_debt_to_ebitda, "max_debt_to_equity": query.max_debt_to_equity,
        "min_rev_growth_yoy": query.min_revenue_growth, "min_roic": query.min_roic, "min_roe": query.min_roe,
        "min_net_margin": query.min_net_margin, "min_fcf_margin": query.min_fcf_margin,
        "min_dividend_yield": query.min_dividend_yield, "as_of": query.as_of, "sort_by": query.sort_by, "sort_dir": query.sort_dir,
    }
    rows = await client.records("/api/v1/screener", params, credentials, limit=query.limit)
    return client.require([{**_listing(row), "price": row.get("price")} for row in rows], "matches")


QuantsetEquityScreenerFetcher = make_fetcher(
    "QuantsetEquityScreenerFetcher", QuantsetEquityScreenerQueryParams, QuantsetEquityScreenerData, _screen,
    doc="Screen the market on valuation, growth, profitability and leverage.")


# --- recent performance --------------------------------------------------------------------------------

async def snapshots(symbol_text: str, credentials) -> list[dict]:
    """The latest snapshot of each symbol, under OpenBB's names."""
    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/snapshots", {"ticker": symbol}, credentials)

    rows = await client.per_symbol(client.symbols(symbol_text), one)
    return [{**_listing(row), "price": row.get("price")} for row in rows]


class QuantsetRecentPerformanceQueryParams(RecentPerformanceQueryParams):
    """QuantSet price performance over standard windows.

    Source: https://quantset.dev/docs/api/snapshots
    """

    __json_schema_extra__ = MULTI


class QuantsetRecentPerformanceData(RecentPerformanceData):
    """QuantSet price change over each window, as normalized percents."""

    __alias_dict__ = {"one_day": "change_1d", "one_week": "change_1w", "one_month": "change_1m", "six_month": "change_6m",
                      "ytd": "change_ytd", "one_year": "change_1y"}

    total_return_1y: float | None = _pct("One-year return with dividends reinvested")


async def _performance(query, credentials):
    return client.require(await snapshots(query.symbol, credentials), "performance")


QuantsetRecentPerformanceFetcher = make_fetcher(
    "QuantsetRecentPerformanceFetcher", QuantsetRecentPerformanceQueryParams, QuantsetRecentPerformanceData, _performance,
    doc="Price change over one day, one week, one month, six months, year to date and one year.")

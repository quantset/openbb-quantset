"""Filings, news, options and macro."""

from __future__ import annotations

from datetime import date as dateType, datetime

from openbb_core.provider.standard_models.company_filings import CompanyFilingsData, CompanyFilingsQueryParams
from openbb_core.provider.standard_models.company_news import CompanyNewsData, CompanyNewsQueryParams
from openbb_core.provider.standard_models.options_chains import OptionsChainsData, OptionsChainsQueryParams
from openbb_core.provider.standard_models.treasury_rates import TreasuryRatesData, TreasuryRatesQueryParams
from openbb_core.provider.standard_models.world_news import WorldNewsData, WorldNewsQueryParams
from openbb_core.provider.standard_models.yield_curve import YieldCurveData, YieldCurveQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import PERCENT, make_fetcher


# --- filings ---------------------------------------------------------------------------------------

class QuantsetCompanyFilingsQueryParams(CompanyFilingsQueryParams):
    """QuantSet index of a company's SEC filings.

    Source: https://quantset.dev/docs/api/sec-filings
    """

    form_type: str | None = Field(default=None, description="One or more SEC forms, comma separated, for example 10-K,10-Q,8-K.")
    start_date: dateType | None = Field(default=None, description="First filing date.")
    end_date: dateType | None = Field(default=None, description="Last filing date.")
    limit: int = Field(default=50, description="Number of filings, newest first, up to 250.")


class QuantsetCompanyFilingsData(CompanyFilingsData):
    """QuantSet filing index entry."""

    __alias_dict__ = {"report_type": "form_type", "report_url": "filing_url"}

    symbol: str | None = Field(default=None, description="Symbol of the company.")
    company_name: str | None = Field(default=None, description="Name of the company.")
    report_date: dateType | None = Field(default=None, description="Period the filing reports on.")
    accession_number: str | None = Field(default=None, description="SEC accession number.")
    items: str | None = Field(default=None, description="Items reported, for an 8-K.")
    primary_document: str | None = Field(default=None, description="File name of the main document.")
    cik: str | None = Field(default=None, description="SEC Central Index Key of the filer.")


async def _filings(query, credentials) -> list[dict]:
    if not query.symbol:
        raise ValueError("QuantSet needs a symbol for company filings.")
    rows = await client.rows("/api/v1/sec/filings", {"ticker": client.symbols(query.symbol)[0], "form_type": query.form_type,
                                                    "start": query.start_date, "end": query.end_date, "limit": min(query.limit, 250)}, credentials)
    return [{**row, "symbol": row.get("symbol") or client.display_symbol(row), "items": ", ".join(row.get("items") or []) or None}
            for row in client.require(rows, "filings")]


QuantsetCompanyFilingsFetcher = make_fetcher(
    "QuantsetCompanyFilingsFetcher", QuantsetCompanyFilingsQueryParams, QuantsetCompanyFilingsData, _filings,
    doc="A company's SEC filings, newest first, with a link to each.")


# --- news ------------------------------------------------------------------------------------------

class QuantsetCompanyNewsQueryParams(CompanyNewsQueryParams):
    """QuantSet company news headlines.

    Source: https://quantset.dev/docs/api/news
    """


class QuantsetCompanyNewsData(CompanyNewsData):
    """QuantSet news headline."""

    __alias_dict__ = {"date": "published_at", "source": "publisher"}

    source: str | None = Field(default=None, description="Publisher of the article.")


class QuantsetWorldNewsQueryParams(WorldNewsQueryParams):
    """QuantSet market news headlines.

    Source: https://quantset.dev/docs/api/news
    """

    topic: str | None = Field(default=None, description="A topic or search phrase.")


class QuantsetWorldNewsData(WorldNewsData):
    """QuantSet news headline."""

    __alias_dict__ = {"date": "published_at", "source": "publisher"}

    source: str | None = Field(default=None, description="Publisher of the article.")


def _in_window(query, rows: list[dict]) -> list[dict]:
    start, end = getattr(query, "start_date", None), getattr(query, "end_date", None)
    out = []
    for row in rows:
        day = str(row.get("published_at") or "")[:10]
        if (start and day < start.isoformat()) or (end and day > end.isoformat()):
            continue
        out.append({**row, "symbols": ",".join(str(item).removeprefix("us:") for item in row.get("related_instrument_ids") or []) or None})
    return out


async def _company_news(query, credentials) -> list[dict]:
    if not query.symbol:
        raise ValueError("QuantSet needs a symbol for company news.")

    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/news", {"ticker": symbol, "limit": min(query.limit or 20, 50)}, credentials)

    return client.require(_in_window(query, await client.per_symbol(client.symbols(query.symbol), one)), "news")


async def _world_news(query, credentials) -> list[dict]:
    rows = await client.rows("/api/v1/news", {"q": query.topic, "limit": min(query.limit or 20, 50)}, credentials)
    return client.require(_in_window(query, rows), "news")


QuantsetCompanyNewsFetcher = make_fetcher(
    "QuantsetCompanyNewsFetcher", QuantsetCompanyNewsQueryParams, QuantsetCompanyNewsData, _company_news, doc="Recent headlines about a company.")
QuantsetWorldNewsFetcher = make_fetcher(
    "QuantsetWorldNewsFetcher", QuantsetWorldNewsQueryParams, QuantsetWorldNewsData, _world_news, doc="Recent market headlines.")


# --- options ---------------------------------------------------------------------------------------

class QuantsetOptionsChainsQueryParams(OptionsChainsQueryParams):
    """QuantSet options chain for one expiration.

    Source: https://quantset.dev/docs/api/options
    """

    expiration: dateType | None = Field(default=None, description="Expiration date. The nearest one by default.")
    max_strikes: int = Field(default=40, description="Strikes on each side of the money, up to 200.")


class QuantsetOptionsChainsData(OptionsChainsData):
    """QuantSet options chain."""

    in_the_money: list[bool | None] = Field(default_factory=list, description="True when the contract is in the money.")


async def _options(query, credentials) -> list[dict]:
    rows = await client.rows("/api/v1/options", {"ticker": client.symbols(query.symbol)[0], "expiration": query.expiration,
                                                "max_strikes": min(query.max_strikes, 200)}, credentials)
    return client.require(rows, "options")


def _chain(query, rows: list[dict]) -> dict:
    chain = rows[0]
    expiration = chain.get("selected_expiration")
    underlying = client.display_symbol(chain)
    days = None
    if expiration:
        days = (dateType.fromisoformat(str(expiration)[:10]) - datetime.now().date()).days
    columns: dict[str, list] = {name: [] for name in (
        "underlying_symbol", "underlying_price", "contract_symbol", "expiration", "dte", "strike", "option_type", "open_interest",
        "volume", "last_trade_price", "bid", "ask", "implied_volatility", "in_the_money")}
    for kind, side in (("call", chain.get("calls") or []), ("put", chain.get("puts") or [])):
        for contract in side:
            columns["underlying_symbol"].append(underlying)
            columns["underlying_price"].append(chain.get("underlying_price"))
            columns["contract_symbol"].append(contract.get("contract_symbol"))
            columns["expiration"].append(expiration)
            columns["dte"].append(days)
            columns["strike"].append(contract.get("strike"))
            columns["option_type"].append(kind)
            columns["open_interest"].append(contract.get("open_interest"))
            columns["volume"].append(contract.get("volume"))
            columns["last_trade_price"].append(contract.get("last_price"))
            columns["bid"].append(contract.get("bid"))
            columns["ask"].append(contract.get("ask"))
            columns["implied_volatility"].append(client.ratio(contract.get("implied_volatility_pct")))
            columns["in_the_money"].append(contract.get("in_the_money"))
    if not columns["contract_symbol"]:
        client.require([], "contracts")
    return columns


QuantsetOptionsChainsFetcher = make_fetcher(
    "QuantsetOptionsChainsFetcher", QuantsetOptionsChainsQueryParams, QuantsetOptionsChainsData, _options, _chain,
    doc="Calls and puts around the money for one expiration, with implied volatility.", single=True)


# --- rates -----------------------------------------------------------------------------------------

TENORS = {"1M": "month_1", "2M": "month_2", "3M": "month_3", "6M": "month_6", "1Y": "year_1", "2Y": "year_2", "3Y": "year_3",
          "5Y": "year_5", "7Y": "year_7", "10Y": "year_10", "20Y": "year_20", "30Y": "year_30"}


class QuantsetTreasuryRatesQueryParams(TreasuryRatesQueryParams):
    """QuantSet US Treasury par yield curve by day.

    Source: https://quantset.dev/docs/api/treasury
    """


class QuantsetTreasuryRatesData(TreasuryRatesData):
    """QuantSet Treasury yields, as normalized percents."""


async def _treasury(query, credentials) -> list[dict]:
    rows = await client.records("/api/v1/treasury", {"start": query.start_date, "end": query.end_date}, credentials, page=1000)
    out = []
    for row in client.require(rows, "Treasury rates"):
        rates = row.get("rates_pct") or {}
        out.append({"date": row["date"], **{field: client.ratio(rates.get(tenor)) for tenor, field in TENORS.items()}})
    return sorted(out, key=lambda item: str(item["date"]))


QuantsetTreasuryRatesFetcher = make_fetcher(
    "QuantsetTreasuryRatesFetcher", QuantsetTreasuryRatesQueryParams, QuantsetTreasuryRatesData, _treasury,
    doc="The US Treasury yield curve for each day.")


class QuantsetYieldCurveQueryParams(YieldCurveQueryParams):
    """QuantSet US Treasury yield curve on one date.

    Source: https://quantset.dev/docs/api/treasury
    """


class QuantsetYieldCurveData(YieldCurveData):
    """QuantSet yield at one maturity."""

    rate: float | None = Field(default=None, description="Yield, as a normalized percent.", json_schema_extra=PERCENT)


async def _curve(query, credentials) -> list[dict]:
    wanted = str(query.date).split(",")[0] if query.date else None
    rows = await client.records("/api/v1/treasury", {"end": wanted, "start": None}, credentials, limit=1 if not wanted else None, page=1000)
    rows = client.require(rows, "Treasury rates")
    latest = max(rows, key=lambda row: str(row["date"]))
    return [{"date": latest["date"], "maturity": field, "rate": client.ratio((latest.get("rates_pct") or {}).get(tenor))}
            for tenor, field in TENORS.items() if (latest.get("rates_pct") or {}).get(tenor) is not None]


QuantsetYieldCurveFetcher = make_fetcher(
    "QuantsetYieldCurveFetcher", QuantsetYieldCurveQueryParams, QuantsetYieldCurveData, _curve,
    doc="The US Treasury yield curve on the latest date, or on a date you give.")

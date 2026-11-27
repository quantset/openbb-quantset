"""Datasets OpenBB has no standard model for. They are reached as obb.quantset.<name>."""

from __future__ import annotations

from datetime import date as dateType
from typing import Literal

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher


def _f(text: str, **extra):
    return Field(default=None, description=text, **extra)


def _pct(text: str):
    return Field(default=None, description=text + ", as a normalized percent.", json_schema_extra=PERCENT)


class _Symbol(QueryParams):
    symbol: str = Field(description="Symbol of the listing, for example AAPL or global:SHEL.L.")


def _tagged(rows: list[dict], **ratios: str) -> list[dict]:
    out = []
    for row in rows:
        item = {**row, "symbol": client.display_symbol(row) or row.get("symbol")}
        for name, source in ratios.items():
            item[name] = client.ratio(row.get(source))
        out.append(item)
    return out


# --- risk and return -------------------------------------------------------------------------------

class QsDrawdownsQueryParams(_Symbol):
    """QuantSet drawdown from the running peak, day by day.

    Source: https://quantset.dev/docs/api/drawdowns
    """

    start_date: dateType = Field(description="First date of the window. The peak is measured from here.")
    end_date: dateType | None = Field(default=None, description="Last date of the window.")
    basis: Literal["price", "total_return"] = Field(default="price", description="Price only, or with dividends reinvested.")


class QsDrawdownsData(Data):
    """QuantSet drawdown on one day."""

    date: dateType = Field(description="The date of the data.")
    symbol: str | None = _f("Symbol of the listing.")
    drawdown: float | None = _pct("Fall from the peak")
    peak_date: dateType | None = _f("Date of the peak the fall is measured from.")
    return_basis: str | None = _f("price or total_return.")


async def _drawdowns(query, credentials):
    rows = await client.records("/api/v1/drawdowns", {"ticker": client.symbols(query.symbol)[0], "start": query.start_date,
                                                    "end": query.end_date, "basis": query.basis}, credentials, page=2000)
    return _tagged(client.require(rows, "drawdowns"), drawdown="drawdown_pct")


QsDrawdownsFetcher = make_fetcher("QsDrawdownsFetcher", QsDrawdownsQueryParams, QsDrawdownsData, _drawdowns,
                                  doc="How far a listing sits below its peak on each day.")


class QsTotalReturnQueryParams(_Symbol):
    """QuantSet total return with dividends reinvested.

    Source: https://quantset.dev/docs/api/total-return
    """

    start_date: dateType | None = Field(default=None, description="First date of the window.")
    end_date: dateType | None = Field(default=None, description="Last date of the window.")


class QsTotalReturnData(Data):
    """QuantSet total return index on one day."""

    date: dateType = Field(description="The date of the data.")
    symbol: str | None = _f("Symbol of the listing.")
    close: float | None = _f("Observed close.")
    total_return_index: float | None = _f("Value of one share bought at the start with every dividend reinvested.")
    price_return: float | None = _pct("Price change over the whole window")
    total_return: float | None = _pct("Return with dividends reinvested over the whole window")


async def _total_return(query, credentials):
    rows = await client.rows("/api/v1/total-return", {"ticker": client.symbols(query.symbol)[0], "start": query.start_date,
                                                     "end": query.end_date, "limit": 2000}, credentials)
    summary = client.require(rows, "total return")[0]
    symbol = client.display_symbol(summary)
    return [{**point, "symbol": symbol, "price_return": client.ratio(summary.get("price_return_pct")),
             "total_return": client.ratio(summary.get("total_return_pct"))} for point in client.require(summary.get("series") or [], "total return")]


QsTotalReturnFetcher = make_fetcher("QsTotalReturnFetcher", QsTotalReturnQueryParams, QsTotalReturnData, _total_return,
                                    doc="A total return series with dividends reinvested at each ex-date.")


class QsCorrelationsQueryParams(QueryParams):
    """QuantSet correlation between listings, across stocks, ETFs, indices and crypto.

    Source: https://quantset.dev/docs/api/analytics-correlations
    """

    __json_schema_extra__ = MULTI

    symbol: str = Field(description="Two or more symbols, comma separated.")
    start_date: dateType | None = Field(default=None, description="First date of the window.")
    end_date: dateType | None = Field(default=None, description="Last date of the window.")
    currency: str | None = Field(default=None, description="Restate every listing in this currency before comparing.")


class QsCorrelationsData(Data):
    """QuantSet correlation of daily returns for one pair."""

    symbol_a: str = Field(description="First listing.")
    symbol_b: str = Field(description="Second listing.")
    correlation: float | None = _f("Correlation of daily returns, from -1 to 1.")
    overlapping_sessions: int | None = _f("Trading days both listings have a return for.")


async def _correlations(query, credentials):
    rows = await client.rows("/api/v1/analytics/correlations", {"tickers": ",".join(client.symbols(query.symbol)), "start": query.start_date,
                                                               "end": query.end_date, "currency": query.currency}, credentials)
    pairs = client.require(rows, "correlations")[0].get("correlations") or []
    short = lambda ident: str(ident).removeprefix("us:")  # noqa: E731
    return client.require([{**pair, "symbol_a": short(pair.get("instrument_a")), "symbol_b": short(pair.get("instrument_b"))} for pair in pairs],
                          "correlations")


QsCorrelationsFetcher = make_fetcher("QsCorrelationsFetcher", QsCorrelationsQueryParams, QsCorrelationsData, _correlations,
                                     doc="How closely listings move together.")


class QsHistoricalPeQueryParams(_Symbol):
    """QuantSet trailing price to earnings by day, using only earnings filed by that day.

    Source: https://quantset.dev/docs/api/historical-valuations
    """

    start_date: dateType | None = Field(default=None, description="First date.")
    end_date: dateType | None = Field(default=None, description="Last date.")


class QsHistoricalPeData(Data):
    """QuantSet trailing P/E on one day."""

    date: dateType = Field(description="The date of the data.")
    symbol: str | None = _f("Symbol of the listing.")
    close: float | None = _f("Close on the day.")
    eps_ttm: float | None = _f("Trailing twelve-month earnings per share known on the day.")
    pe_ttm: float | None = _f("Close divided by trailing earnings per share.")
    eps_period_end: dateType | None = _f("Last day of the earnings period used.")
    eps_filed_at: dateType | None = _f("Date those earnings were filed.")


async def _pe(query, credentials):
    rows = await client.records("/api/v1/historical-valuations", {"ticker": client.symbols(query.symbol)[0], "start": query.start_date,
                                                                 "end": query.end_date}, credentials)
    return _tagged(client.require(rows, "valuations"))


QsHistoricalPeFetcher = make_fetcher("QsHistoricalPeFetcher", QsHistoricalPeQueryParams, QsHistoricalPeData, _pe,
                                     doc="Trailing P/E through time with no look-ahead.")


# --- company detail --------------------------------------------------------------------------------

class QsRevenueSegmentsQueryParams(_Symbol):
    """QuantSet revenue by business segment.

    Source: https://quantset.dev/docs/api/segments
    """

    year: int | None = Field(default=None, description="Limit to one fiscal year.")
    limit: int = Field(default=100, description="Maximum number of rows.")


class QsRevenueSegmentsData(Data):
    """QuantSet revenue for one segment in one period."""

    symbol: str | None = _f("Symbol of the company.")
    year: int | None = _f("Fiscal year.")
    quarter: str | None = _f("Fiscal quarter, when the row is quarterly.")
    period: str | None = _f("Period label, for example 2026Q3.")
    segment: str | None = _f("Name of the segment.")
    revenue: float | None = _f("Revenue of the segment.")


async def _segments(query, credentials):
    rows = await client.rows("/api/v1/segments", {"ticker": client.symbols(query.symbol)[0], "year": query.year, "limit": query.limit}, credentials)
    return _tagged(client.require(rows, "segments"))


QsRevenueSegmentsFetcher = make_fetcher("QsRevenueSegmentsFetcher", QsRevenueSegmentsQueryParams, QsRevenueSegmentsData, _segments,
                                        doc="Where a company's revenue comes from.")


class QsEmployeesQueryParams(_Symbol):
    """QuantSet employee count by year.

    Source: https://quantset.dev/docs/api/employees
    """


class QsEmployeesData(Data):
    """QuantSet employee count for one year."""

    symbol: str | None = _f("Symbol of the company.")
    year: int | None = _f("Fiscal year.")
    employees: int | None = Field(default=None, description="Number of employees.", alias="employee_count")


async def _employees(query, credentials):
    rows = await client.rows("/api/v1/employees", {"ticker": client.symbols(query.symbol)[0], "limit": 40}, credentials)
    return _tagged(client.require(rows, "employee counts"))


QsEmployeesFetcher = make_fetcher("QsEmployeesFetcher", QsEmployeesQueryParams, QsEmployeesData, _employees, doc="Headcount by year.")


class QsPayVersusPerformanceQueryParams(_Symbol):
    """QuantSet executive pay against shareholder return, from the proxy statement.

    Source: https://quantset.dev/docs/api/executive-compensation
    """


class QsPayVersusPerformanceData(Data):
    """QuantSet pay versus performance for one year."""

    __alias_dict__ = {"ceo_total_compensation": "ceoTotalComp", "ceo_compensation_actually_paid": "ceoActuallyPaid",
                      "other_executives_average_total": "neoAvgTotalComp", "other_executives_average_actually_paid": "neoAvgActuallyPaid",
                      "company_total_shareholder_return": "companyTsr", "peer_total_shareholder_return": "peerTsr"}

    symbol: str | None = _f("Symbol of the company.")
    year: int | None = _f("Fiscal year.")
    ceo_total_compensation: float | None = _f("CEO pay as reported in the summary table.")
    ceo_compensation_actually_paid: float | None = _f("CEO compensation actually paid.")
    other_executives_average_total: float | None = _f("Average reported pay of the other named executives.")
    other_executives_average_actually_paid: float | None = _f("Average compensation actually paid to the other named executives.")
    company_total_shareholder_return: float | None = _f("Value of 100 invested in the company at the start of the measured period.")
    peer_total_shareholder_return: float | None = _f("Value of 100 invested in the peer group over the same period.")


async def _pay(query, credentials):
    rows = await client.rows("/api/v1/executive-compensation", {"ticker": client.symbols(query.symbol)[0], "limit": 20}, credentials)
    return _tagged(client.require(rows, "pay data"))


QsPayVersusPerformanceFetcher = make_fetcher("QsPayVersusPerformanceFetcher", QsPayVersusPerformanceQueryParams, QsPayVersusPerformanceData, _pay,
                                             doc="What the CEO was paid against what shareholders earned.")


class QsInsiderActivityQueryParams(_Symbol):
    """QuantSet count of insider buys and sells over a window.

    Source: https://quantset.dev/docs/api/insider-activity
    """

    start_date: dateType | None = Field(default=None, description="First date. One year back by default.")
    end_date: dateType | None = Field(default=None, description="Last date.")


class QsInsiderActivityData(Data):
    """QuantSet insider activity summary."""

    symbol: str | None = _f("Symbol of the company.")
    window_start: dateType | None = _f("First date counted.")
    window_end: dateType | None = _f("Last date counted.")
    observed_buys: int | None = _f("Open-market purchases in the window.")
    observed_sells: int | None = _f("Sales in the window.")
    data_through_date: dateType | None = _f("Latest filing date the count includes.")
    coverage: str | None = _f("full or partial, depending on how recent the filings are.")


async def _insider_activity(query, credentials):
    rows = await client.rows("/api/v1/insider-activity", {"ticker": client.symbols(query.symbol)[0], "start": query.start_date,
                                                         "end": query.end_date}, credentials)
    return _tagged(client.require(rows, "insider activity"))


QsInsiderActivityFetcher = make_fetcher("QsInsiderActivityFetcher", QsInsiderActivityQueryParams, QsInsiderActivityData, _insider_activity,
                                        doc="Whether insiders have been buying or selling.")


class QsAnalystRatingsQueryParams(_Symbol):
    """QuantSet dated analyst rank and factor grades.

    Source: https://quantset.dev/docs/api/analyst-ratings
    """

    start_date: dateType | None = Field(default=None, description="First date.")
    end_date: dateType | None = Field(default=None, description="Last date.")
    limit: int = Field(default=52, description="Number of observations, newest first.")


class QsAnalystRatingsData(Data):
    """QuantSet rank and grades on one date."""

    date: dateType = Field(description="The date of the data.")
    symbol: str | None = _f("Symbol of the company.")
    rank: str | None = _f("Consensus rank, from Strong Buy to Strong Sell.")
    value_grade: str | None = _f("Value grade, A to F.")
    growth_grade: str | None = _f("Growth grade, A to F.")
    momentum_grade: str | None = _f("Momentum grade, A to F.")
    vgm_grade: str | None = _f("Combined grade, A to F.")


async def _ratings(query, credentials):
    rows = await client.records("/api/v1/analyst-ratings", {"ticker": client.symbols(query.symbol)[0], "start": query.start_date,
                                                           "end": query.end_date}, credentials, limit=query.limit)
    return _tagged(client.require(rows, "ratings"))


QsAnalystRatingsFetcher = make_fetcher("QsAnalystRatingsFetcher", QsAnalystRatingsQueryParams, QsAnalystRatingsData, _ratings,
                                       doc="How the analyst rank and factor grades changed over time.")


# --- filings ---------------------------------------------------------------------------------------

class QsFilingSearchQueryParams(_Symbol):
    """QuantSet search inside a company's 10-K, 10-Q, 8-K and proxy filings.

    Source: https://quantset.dev/docs/api/sec-filing-search
    """

    query: str = Field(description="Words to search for, for example data center.")
    forms: str | None = Field(default=None, description="Forms to search, comma separated, for example 10-K,10-Q.")
    limit: int = Field(default=10, description="Number of passages.")


class QsFilingSearchData(Data):
    """One passage that matches, with a link that opens the filing at that passage."""

    symbol: str | None = _f("Symbol of the company.")
    form_type: str | None = _f("Form the passage is in.")
    filing_date: dateType | None = _f("Date the filing was made.")
    item: str | None = _f("Item of the form, for example 1A.")
    excerpt: str | None = _f("The matching passage, word for word.")
    citation_url: str | None = _f("Link that opens the filing at the passage.")
    filing_url: str | None = _f("Link to the filing.")
    accession_number: str | None = _f("SEC accession number.")


async def _filing_search(query, credentials):
    rows = await client.rows("/api/v1/sec/filing-search", {"ticker": client.symbols(query.symbol)[0], "q": query.query, "forms": query.forms,
                                                          "limit": query.limit}, credentials)
    return _tagged(client.require(rows, "passages"))


QsFilingSearchFetcher = make_fetcher("QsFilingSearchFetcher", QsFilingSearchQueryParams, QsFilingSearchData, _filing_search,
                                     doc="Find what a company said about a topic, with a citation.")


class QsFilingSectionsQueryParams(_Symbol):
    """QuantSet clean text of one section of a filing, such as Risk Factors.

    Source: https://quantset.dev/docs/api/sec-filing-sections
    """

    form: str = Field(default="10-K", description="The form: 10-K, 10-Q or 8-K.")
    item: str | None = Field(default=None, description="Item to read, for example 1A for Risk Factors or 7 for MD&A.")
    accession_number: str | None = Field(default=None, description="A specific filing. The latest by default.")


class QsFilingSectionsData(Data):
    """One section of a filing."""

    symbol: str | None = _f("Symbol of the company.")
    form_type: str | None = _f("The form.")
    filing_date: dateType | None = _f("Date the filing was made.")
    item: str | None = _f("Item of the form.")
    title: str | None = _f("Title of the section.")
    text: str | None = _f("Text of the section.")
    filing_url: str | None = _f("Link to the filing.")
    accession_number: str | None = _f("SEC accession number.")


async def _sections(query, credentials):
    rows = await client.rows("/api/v1/sec/filing-sections", {"ticker": client.symbols(query.symbol)[0], "form": query.form, "item": query.item,
                                                            "accession_number": query.accession_number}, credentials)
    return _tagged(client.require(rows, "sections"))


QsFilingSectionsFetcher = make_fetcher("QsFilingSectionsFetcher", QsFilingSectionsQueryParams, QsFilingSectionsData, _sections,
                                       doc="Read a section of a 10-K, 10-Q or 8-K as plain text.")


class QsGuidanceQueryParams(_Symbol):
    """QuantSet forward guidance a company gave in its earnings releases.

    Source: https://quantset.dev/docs/api/kpi-guidance
    """

    limit: int = Field(default=4, description="Number of earnings releases to read, newest first.")


class QsGuidanceData(Data):
    """One guided figure."""

    symbol: str | None = _f("Symbol of the company.")
    filing_date: dateType | None = _f("Date of the earnings release.")
    period: str | None = _f("Period the guidance is for.")
    metric_name: str | None = _f("What was guided, for example revenue.")
    low: float | None = _f("Low end of the range.")
    high: float | None = _f("High end of the range.")
    midpoint: float | None = _f("Middle of the range.")
    unit: str | None = _f("Unit of the figures.")
    excerpt: str | None = _f("The sentence the guidance was read from.")
    citation_url: str | None = _f("Link to the release.")


async def _guidance(query, credentials):
    rows = await client.rows("/api/v1/kpi/guidance", {"ticker": client.symbols(query.symbol)[0], "limit": query.limit}, credentials)
    return _tagged(client.require(rows, "guidance"))


QsGuidanceFetcher = make_fetcher("QsGuidanceFetcher", QsGuidanceQueryParams, QsGuidanceData, _guidance,
                                 doc="What management guided for, with the sentence it came from.")


class QsIpoFilingsQueryParams(QueryParams):
    """QuantSet IPO registration filings (S-1, F-1 and 424B4).

    Source: https://quantset.dev/docs/api/ipos
    """

    start_date: dateType | None = Field(default=None, description="First filing date.")
    end_date: dateType | None = Field(default=None, description="Last filing date.")
    limit: int = Field(default=50, description="Number of filings, newest first.")


class QsIpoFilingsData(Data):
    """One IPO filing."""

    filing_date: dateType | None = _f("Date the filing was made.")
    company_name: str | None = _f("Name of the company.")
    symbol: str | None = Field(default=None, description="Ticker the company proposes.", alias="proposed_symbol")
    proposed_exchange: str | None = _f("Exchange the company proposes to list on.")
    form_type: str | None = _f("The form filed.")
    classification: str | None = _f("Kind of offering.")
    price_range_low: float | None = _f("Low end of the proposed price range.")
    price_range_high: float | None = _f("High end of the proposed price range.")
    filing_url: str | None = _f("Link to the filing.")
    cik: str | None = _f("SEC Central Index Key of the company.")


async def _ipos(query, credentials):
    rows = await client.rows("/api/v1/ipos", {"start": query.start_date, "end": query.end_date, "limit": query.limit}, credentials)
    return [{**row, "proposed_symbol": row.get("proposed_symbol") or row.get("symbol")} for row in client.require(rows, "IPO filings")]


QsIpoFilingsFetcher = make_fetcher("QsIpoFilingsFetcher", QsIpoFilingsQueryParams, QsIpoFilingsData, _ipos,
                                   doc="Companies that have filed to go public.")


class QsManagerPortfolioQueryParams(QueryParams):
    """QuantSet 13F portfolio of one investment manager.

    Source: https://quantset.dev/docs/api/institutional-holders
    """

    manager: str | None = Field(default=None, description="Name of the manager, for example Berkshire.")
    manager_cik: str | None = Field(default=None, description="SEC Central Index Key of the manager.")
    as_of: dateType | None = Field(default=None, description="Point in time. Uses only filings made on or before this date.")
    limit: int = Field(default=100, description="Number of positions, largest first.")


class QsManagerPortfolioData(Data):
    """One position in the manager's portfolio."""

    symbol: str | None = _f("Symbol of the holding.")
    issuer_name: str | None = _f("Name of the issuer.")
    cusip: str | None = _f("CUSIP of the security.")
    put_call: str | None = _f("PUT or CALL for an option position.")
    shares: float | None = _f("Shares held.")
    value: float | None = Field(default=None, description="Value of the position in US dollars.", alias="market_value_usd")
    portfolio_weight: float | None = _pct("Share of the portfolio")
    shares_change: float | None = Field(default=None, description="Change in shares from the prior quarter.", alias="shares_change_qoq")
    position_change: str | None = _f("new, increased, decreased, unchanged or closed.")
    report_date: dateType | None = _f("Quarter end the portfolio is reported for.")
    filing_date: dateType | None = _f("Date the portfolio was filed.")
    holder: str | None = _f("Name of the manager.")


async def _manager(query, credentials):
    if not query.manager and not query.manager_cik:
        raise ValueError("Give a manager name or a manager_cik.")
    rows = await client.rows("/api/v1/institutional-holders", {"holder": query.manager, "holder_cik": query.manager_cik, "as_of": query.as_of,
                                                              "limit": query.limit}, credentials)
    return _tagged(client.require(rows, "positions"), portfolio_weight="portfolio_weight_pct")


QsManagerPortfolioFetcher = make_fetcher("QsManagerPortfolioFetcher", QsManagerPortfolioQueryParams, QsManagerPortfolioData, _manager,
                                         doc="What an investment manager holds, from its 13F.")


# --- macro -----------------------------------------------------------------------------------------

class QsCentralBankRatesQueryParams(QueryParams):
    """QuantSet policy rates of the major central banks.

    Source: https://quantset.dev/docs/api/macro-central-bank-rates
    """


class QsCentralBankRatesData(Data):
    """One central bank's policy rate."""

    central_bank: str | None = _f("Name of the central bank.")
    bank_code: str | None = _f("Short code for the bank.")
    currency: str | None = _f("Currency the bank manages.")
    date: dateType | None = _f("Date of the rate.")
    policy_rate: float | None = _pct("Policy rate")
    prior_rate: float | None = _pct("Rate before the last change")
    last_change_bps: float | None = _f("Size of the last change, in basis points.")
    last_change_date: dateType | None = _f("Date of the last change.")


async def _central_banks(query, credentials):
    rows = await client.rows("/api/v1/macro/central-bank-rates", {}, credentials)
    return [{**row, "policy_rate": client.ratio(row.get("policy_rate_pct")), "prior_rate": client.ratio(row.get("prior_rate_pct"))}
            for row in client.require(rows, "policy rates")]


QsCentralBankRatesFetcher = make_fetcher("QsCentralBankRatesFetcher", QsCentralBankRatesQueryParams, QsCentralBankRatesData, _central_banks,
                                         doc="Where the major central banks have set rates.")


class QsMacroIndicatorsQueryParams(QueryParams):
    """QuantSet economic time series, such as CPI, unemployment and the federal funds rate.

    Source: https://quantset.dev/docs/api/macro-indicators
    """

    __json_schema_extra__ = MULTI

    symbol: str = Field(description="One or more series IDs, comma separated, for example UNRATE,FEDFUNDS,CPIAUCSL.")
    start_date: dateType | None = Field(default=None, description="First date.")
    end_date: dateType | None = Field(default=None, description="Last date.")
    latest_only: bool = Field(default=False, description="Return only the most recent value of each series.")


class QsMacroIndicatorsData(Data):
    """One observation of a series."""

    date: dateType = Field(description="The date of the data.")
    symbol: str = Field(description="ID of the series.", alias="series_id")
    value: float | None = _f("Value of the series.")
    title: str | None = _f("Name of the series.")


async def _indicators(query, credentials):
    rows = await client.records("/api/v1/macro/indicators", {"series_ids": ",".join(client.symbols(query.symbol)), "start": query.start_date,
                                                            "end": query.end_date, "latest_only": query.latest_only or None}, credentials)
    return client.require(rows, "observations")


QsMacroIndicatorsFetcher = make_fetcher("QsMacroIndicatorsFetcher", QsMacroIndicatorsQueryParams, QsMacroIndicatorsData, _indicators,
                                        doc="History for any economic series in the catalog.")


class QsMacroSearchQueryParams(QueryParams):
    """QuantSet search of the economic series catalog.

    Source: https://quantset.dev/docs/api/macro-series
    """

    query: str = Field(default="", description="Words to search for, for example rate.")
    limit: int = Field(default=100, description="Maximum number of series.")


class QsMacroSearchData(Data):
    """One economic series."""

    symbol: str = Field(description="ID of the series.", alias="series_id")
    title: str | None = _f("Name of the series.")
    category: str | None = _f("Category of the series.")
    first_date: dateType | None = _f("First observation.")
    last_date: dateType | None = _f("Latest observation.")
    latest_value: float | None = _f("Latest value.")


async def _macro_search(query, credentials):
    rows = await client.records("/api/v1/macro/series", {"q": query.query or None}, credentials, limit=query.limit)
    return client.require(rows, "series")


QsMacroSearchFetcher = make_fetcher("QsMacroSearchFetcher", QsMacroSearchQueryParams, QsMacroSearchData, _macro_search,
                                    doc="Find an economic series by name.")

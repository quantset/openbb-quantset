"""Analyst expectations and earnings: estimates, price targets, surprises and the earnings calendar."""

from __future__ import annotations

from datetime import date as dateType

from openbb_core.provider.standard_models.calendar_earnings import CalendarEarningsData, CalendarEarningsQueryParams
from openbb_core.provider.standard_models.forward_eps_estimates import ForwardEpsEstimatesData, ForwardEpsEstimatesQueryParams
from openbb_core.provider.standard_models.forward_sales_estimates import (
    ForwardSalesEstimatesData,
    ForwardSalesEstimatesQueryParams,
)
from openbb_core.provider.standard_models.historical_eps import HistoricalEpsData, HistoricalEpsQueryParams
from openbb_core.provider.standard_models.price_target_consensus import (
    PriceTargetConsensusData,
    PriceTargetConsensusQueryParams,
)
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher

ESTIMATE_ALIASES = {"date": "as_of", "mean": "consensus", "low_estimate": "low", "high_estimate": "high",
                    "number_of_analysts": "analyst_count", "fiscal_period": "period"}


class QuantsetForwardEpsEstimatesQueryParams(ForwardEpsEstimatesQueryParams):
    """QuantSet consensus earnings-per-share estimates.

    Source: https://quantset.dev/docs/api/estimates
    """

    __json_schema_extra__ = MULTI

    as_of: dateType | None = Field(default=None, description="Point in time. The estimates as they stood on this date.")
    history: bool = Field(default=False, description="Also return past forecast periods.")


class QuantsetForwardEpsEstimatesData(ForwardEpsEstimatesData):
    """QuantSet earnings-per-share consensus for one forecast period."""

    __alias_dict__ = ESTIMATE_ALIASES

    period_ending: dateType | None = Field(default=None, description="Last day of the period being forecast.")
    year_ago: float | None = Field(default=None, description="The same figure one year earlier.")
    recent: float | None = Field(default=None, description="The most recent single estimate.")


class QuantsetForwardSalesEstimatesQueryParams(ForwardSalesEstimatesQueryParams):
    """QuantSet consensus revenue estimates.

    Source: https://quantset.dev/docs/api/estimates
    """

    __json_schema_extra__ = MULTI

    as_of: dateType | None = Field(default=None, description="Point in time. The estimates as they stood on this date.")
    history: bool = Field(default=False, description="Also return past forecast periods.")


class QuantsetForwardSalesEstimatesData(ForwardSalesEstimatesData):
    """QuantSet revenue consensus for one forecast period."""

    __alias_dict__ = ESTIMATE_ALIASES

    period_ending: dateType | None = Field(default=None, description="Last day of the period being forecast.")
    year_ago: float | None = Field(default=None, description="The same figure one year earlier.")


def _estimates(metric: str):
    async def extract(query, credentials) -> list[dict]:
        if not query.symbol:
            raise ValueError("QuantSet needs a symbol for analyst estimates.")

        async def one(symbol: str) -> list[dict]:
            return await client.rows("/api/v1/estimates", {"ticker": symbol, "metric": metric, "as_of": query.as_of,
                                                         "history": query.history, "limit": 40}, credentials)

        rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "estimates")
        return [{**row, "symbol": client.display_symbol(row), "period_ending": row.get("period_end")} for row in rows]

    return extract


QuantsetForwardEpsEstimatesFetcher = make_fetcher(
    "QuantsetForwardEpsEstimatesFetcher", QuantsetForwardEpsEstimatesQueryParams, QuantsetForwardEpsEstimatesData, _estimates("eps"),
    doc="Consensus earnings-per-share estimates with the range and the number of analysts.")
QuantsetForwardSalesEstimatesFetcher = make_fetcher(
    "QuantsetForwardSalesEstimatesFetcher", QuantsetForwardSalesEstimatesQueryParams, QuantsetForwardSalesEstimatesData, _estimates("revenue"),
    doc="Consensus revenue estimates with the range and the number of analysts.")


# --- price targets -----------------------------------------------------------------------------------

class QuantsetPriceTargetConsensusQueryParams(PriceTargetConsensusQueryParams):
    """QuantSet analyst price targets and buy, hold and sell counts.

    Source: https://quantset.dev/docs/api/analyst-consensus
    """

    __json_schema_extra__ = MULTI


class QuantsetPriceTargetConsensusData(PriceTargetConsensusData):
    """QuantSet price target consensus."""

    __alias_dict__ = {"target_high": "target_high_price", "target_low": "target_low_price", "target_consensus": "target_mean_price",
                      "target_median": "target_median_price", "recommendation": "recommendation_key",
                      "number_of_analysts": "analyst_count", "currency": "quote_currency"}

    current_price: float | None = Field(default=None, description="Latest price.")
    currency: str | None = Field(default=None, description="Currency of the prices.")
    upside: float | None = Field(default=None, description="Mean target against the latest price, as a normalized percent.", json_schema_extra=PERCENT)
    recommendation: str | None = Field(default=None, description="Consensus recommendation.")
    number_of_analysts: int | None = Field(default=None, description="Number of analysts.")
    strong_buy: int | None = Field(default=None, description="Analysts rating strong buy.")
    buy: int | None = Field(default=None, description="Analysts rating buy.")
    hold: int | None = Field(default=None, description="Analysts rating hold.")
    sell: int | None = Field(default=None, description="Analysts rating sell.")
    strong_sell: int | None = Field(default=None, description="Analysts rating strong sell.")
    forward_pe: float | None = Field(default=None, description="Price to forward earnings.")
    next_earnings_date: dateType | None = Field(default=None, description="Next scheduled earnings date.")


async def _targets(query, credentials) -> list[dict]:
    if not query.symbol:
        raise ValueError("QuantSet needs a symbol for price targets.")

    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/analyst-consensus", {"ticker": symbol}, credentials)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "price targets")
    return [{**row, "symbol": client.display_symbol(row), "upside": client.ratio(row.get("upside_pct"))} for row in rows]


QuantsetPriceTargetConsensusFetcher = make_fetcher(
    "QuantsetPriceTargetConsensusFetcher", QuantsetPriceTargetConsensusQueryParams, QuantsetPriceTargetConsensusData, _targets,
    doc="Mean, median, high and low price targets with the count of each rating.")


# --- earnings ----------------------------------------------------------------------------------------

class QuantsetHistoricalEpsQueryParams(HistoricalEpsQueryParams):
    """QuantSet reported earnings against the consensus.

    Source: https://quantset.dev/docs/api/earnings
    """

    __json_schema_extra__ = MULTI

    limit: int = Field(default=8, description="Number of quarters, newest first.")


class QuantsetHistoricalEpsData(HistoricalEpsData):
    """QuantSet earnings surprise for one quarter."""

    __alias_dict__ = {"date": "period_end", "eps_actual": "actual_eps", "eps_estimated": "estimated_eps"}

    surprise_percent: float | None = Field(default=None, description="Actual against the estimate, as a normalized percent.", json_schema_extra=PERCENT)


async def _eps(query, credentials) -> list[dict]:
    async def one(symbol: str) -> list[dict]:
        return await client.records("/api/v1/earnings", {"ticker": symbol}, credentials, limit=query.limit)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "earnings")
    return [{**row, "symbol": client.display_symbol(row), "surprise_percent": client.ratio(row.get("surprise_pct"))} for row in rows]


QuantsetHistoricalEpsFetcher = make_fetcher(
    "QuantsetHistoricalEpsFetcher", QuantsetHistoricalEpsQueryParams, QuantsetHistoricalEpsData, _eps,
    doc="Reported earnings per share against the estimate, quarter by quarter.")


class QuantsetCalendarEarningsQueryParams(CalendarEarningsQueryParams):
    """QuantSet earnings calendar for the whole market or one company.

    Source: https://quantset.dev/docs/api/calendar-earnings
    """

    symbol: str | None = Field(default=None, description="Limit the calendar to one company.")
    min_market_cap: float | None = Field(default=None, description="Smallest market capitalization, in billions of US dollars.")
    limit: int = Field(default=500, description="Maximum number of rows.")


class QuantsetCalendarEarningsData(CalendarEarningsData):
    """QuantSet scheduled or past earnings date."""

    __alias_dict__ = {"report_date": "date", "reporting_time": "timing"}

    reporting_time: str | None = Field(default=None, description="Before the open, after the close, or unknown.")
    market_cap: float | None = Field(default=None, description="Market capitalization in US dollars.")


async def _calendar(query, credentials) -> list[dict]:
    rows = await client.records("/api/v1/calendar/earnings", {"ticker": query.symbol, "start": query.start_date, "end": query.end_date,
                                                             "min_market_cap_b": query.min_market_cap}, credentials, limit=query.limit)
    rows = client.require(rows, "earnings dates")
    return [{**row, "symbol": client.display_symbol(row),
             "market_cap": None if row.get("market_cap_b") is None else row["market_cap_b"] * 1e9} for row in rows]


QuantsetCalendarEarningsFetcher = make_fetcher(
    "QuantsetCalendarEarningsFetcher", QuantsetCalendarEarningsQueryParams, QuantsetCalendarEarningsData, _calendar,
    doc="Who reports earnings and when.")

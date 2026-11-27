"""Funds: what an ETF is, what it holds, and which ETFs hold a stock."""

from __future__ import annotations

from datetime import date as dateType

from openbb_core.provider.standard_models.etf_equity_exposure import EtfEquityExposureData, EtfEquityExposureQueryParams
from openbb_core.provider.standard_models.etf_holdings import EtfHoldingsData, EtfHoldingsQueryParams
from openbb_core.provider.standard_models.etf_info import EtfInfoData, EtfInfoQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher


class QuantsetEtfInfoQueryParams(EtfInfoQueryParams):
    """QuantSet ETF profile, from the fund's own SEC filings.

    Source: https://quantset.dev/docs/api/etf-profile
    """

    __json_schema_extra__ = MULTI


class QuantsetEtfInfoData(EtfInfoData):
    """QuantSet ETF profile."""

    __alias_dict__ = {"name": "official_fund_name", "issuer": "sponsor", "expense_ratio": "expense_ratio_pct_ratio"}

    exchange: str | None = Field(default=None, description="Exchange the fund trades on.")
    asset_class: str | None = Field(default=None, description="What the fund invests in.")
    fund_category: str | None = Field(default=None, description="Category of the fund.")
    benchmark_index: str | None = Field(default=None, description="Index the fund tracks.")
    is_index_fund: bool | None = Field(default=None, description="True for a fund that tracks an index.")
    is_leveraged_or_inverse: bool | None = Field(default=None, description="True for a leveraged or inverse fund.")
    daily_target_multiple: float | None = Field(default=None, description="Daily return the fund targets, as a multiple of its index.")
    net_assets: float | None = Field(default=None, description="Net assets in US dollars.")
    expense_ratio: float | None = Field(default=None, description="Annual expense ratio, as a normalized percent.", json_schema_extra=PERCENT)
    holdings_as_of: dateType | None = Field(default=None, description="Date of the latest holdings report.")
    cik: str | None = Field(default=None, description="SEC Central Index Key of the fund's registrant.")


async def _info(query, credentials) -> list[dict]:
    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/etf-profile", {"ticker": symbol}, credentials)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "fund profile")
    return [{**row, "symbol": client.display_symbol(row), "net_assets": row.get("net_assets_usd"),
             "expense_ratio_pct_ratio": client.ratio(row.get("expense_ratio_pct")), "holdings_as_of": row.get("nport_report_date"),
             "is_leveraged_or_inverse": row.get("is_leveraged_or_inverse_index")} for row in rows]


QuantsetEtfInfoFetcher = make_fetcher(
    "QuantsetEtfInfoFetcher", QuantsetEtfInfoQueryParams, QuantsetEtfInfoData, _info,
    doc="A fund's sponsor, benchmark, size, cost and structure.")


class QuantsetEtfHoldingsQueryParams(EtfHoldingsQueryParams):
    """QuantSet ETF holdings with weights.

    Source: https://quantset.dev/docs/api/etf-holdings
    """

    as_of: dateType | None = Field(default=None, description="Point in time. The holdings as last reported on or before this date.")
    sector: str | None = Field(default=None, description="Limit to holdings in one sector.")
    limit: int = Field(default=2000, description="Number of holdings, largest first, up to 2,000.")


class QuantsetEtfHoldingsData(EtfHoldingsData):
    """One position held by the fund."""

    __alias_dict__ = {"symbol": "ticker", "name": "issuer", "value": "market_value", "currency": "market_currency"}

    instrument_id: str | None = Field(default=None, description="QuantSet's ID for the holding, when it is a listed security.")
    weight: float | None = Field(default=None, description="Share of the fund, as a normalized percent.", json_schema_extra=PERCENT)
    shares: float | None = Field(default=None, description="Shares held.")
    value: float | None = Field(default=None, description="Market value of the position.")
    currency: str | None = Field(default=None, description="Currency of the market value.")
    country: str | None = Field(default=None, description="Country of the holding.")
    sector: str | None = Field(default=None, description="Sector of the holding.")
    isin: str | None = Field(default=None, description="ISIN of the holding.")
    as_of: dateType | None = Field(default=None, description="Date the holdings were reported for.")


async def _holdings(query, credentials) -> list[dict]:
    rows = await client.rows("/api/v1/etf-holdings", {"ticker": client.symbols(query.symbol)[0], "as_of": query.as_of, "sector": query.sector,
                                                     "limit": min(query.limit, 2000)}, credentials)
    return [{**row, "weight": client.ratio(row.get("weight_pct")), "instrument_id": row.get("constituent_instrument_id")}
            for row in client.require(rows, "holdings")]


QuantsetEtfHoldingsFetcher = make_fetcher(
    "QuantsetEtfHoldingsFetcher", QuantsetEtfHoldingsQueryParams, QuantsetEtfHoldingsData, _holdings,
    doc="Every position in a fund, with its weight, for 4,899 ETFs.")


class QuantsetEtfEquityExposureQueryParams(EtfEquityExposureQueryParams):
    """QuantSet ETFs that hold a stock.

    Source: https://quantset.dev/docs/api/etf-exposures
    """

    __json_schema_extra__ = MULTI

    limit: int = Field(default=50, description="Number of funds per stock, largest weight first.")


class QuantsetEtfEquityExposureData(EtfEquityExposureData):
    """One fund's position in the stock."""

    __alias_dict__ = {"etf_symbol": "fund_symbol", "equity_symbol": "ticker"}

    etf_name: str | None = Field(default=None, description="Name of the fund.")
    as_of: dateType | None = Field(default=None, description="Date the holdings were reported for.")


async def _exposure(query, credentials) -> list[dict]:
    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/etf-exposures", {"ticker": symbol, "limit": query.limit}, credentials)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "fund exposure")
    return [{**row, "weight": client.ratio(row.get("weight_pct")), "etf_name": row.get("fund_name")} for row in rows]


QuantsetEtfEquityExposureFetcher = make_fetcher(
    "QuantsetEtfEquityExposureFetcher", QuantsetEtfEquityExposureQueryParams, QuantsetEtfEquityExposureData, _exposure,
    doc="Which ETFs hold a stock, and how much of each fund it is.")

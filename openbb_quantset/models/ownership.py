"""Who owns and trades a stock: insiders, institutions, members of Congress and short sellers."""

from __future__ import annotations

from datetime import date as dateType

from openbb_core.provider.standard_models.government_trades import GovernmentTradesData, GovernmentTradesQueryParams
from openbb_core.provider.standard_models.insider_trading import InsiderTradingData, InsiderTradingQueryParams
from openbb_core.provider.standard_models.institutional_ownership import (
    InstitutionalOwnershipData,
    InstitutionalOwnershipQueryParams,
)
from openbb_core.provider.standard_models.short_volume import ShortVolumeData, ShortVolumeQueryParams
from pydantic import Field

from openbb_quantset.utils import client
from openbb_quantset.utils.build import PERCENT, make_fetcher


class QuantsetInsiderTradingQueryParams(InsiderTradingQueryParams):
    """QuantSet insider transactions from SEC Forms 3, 4 and 5.

    Source: https://quantset.dev/docs/api/sec-insider-transactions
    """

    transaction_code: str | None = Field(default=None, description="SEC transaction code, for example P for an open-market buy or S for a sale.")
    min_value: float | None = Field(default=None, description="Smallest transaction value in US dollars.")
    exclude_planned: bool = Field(default=False, description="Leave out trades made under a 10b5-1 plan.")
    start_date: dateType | None = Field(default=None, description="First transaction date.")
    end_date: dateType | None = Field(default=None, description="Last transaction date.")


class QuantsetInsiderTradingData(InsiderTradingData):
    """QuantSet insider transaction."""

    __alias_dict__ = {"company_cik": "issuer_cik", "transaction_type": "transaction_code", "acquisition_or_disposition": "acquired_disposed",
                      "security_type": "security_title", "securities_owned": "shares_after", "securities_transacted": "shares",
                      "transaction_price": "price_per_share"}

    form: str | None = Field(default=None, description="The form filed: 3, 4 or 5.")
    transaction_value: float | None = Field(default=None, description="Shares times price, in US dollars.")
    is_buy: bool | None = Field(default=None, description="True for a purchase, False for a sale.")
    is_planned: bool | None = Field(default=None, description="True when the trade was made under a 10b5-1 plan.")
    is_amendment: bool | None = Field(default=None, description="True when the filing amends an earlier one.")
    owner_relationship: str | None = Field(default=None, description="The owner's relationship to the company.")
    accession: str | None = Field(default=None, description="SEC accession number of the filing.")


async def _insiders(query, credentials) -> list[dict]:
    rows = await client.records("/api/v1/sec/insider-transactions", {
        "ticker": client.symbols(query.symbol)[0], "transaction_code": query.transaction_code, "min_value": query.min_value,
        "exclude_10b5_1": query.exclude_planned or None, "start": query.start_date, "end": query.end_date,
    }, credentials, limit=query.limit or 500)
    out = []
    for row in client.require(rows, "insider transactions"):
        owner = (row.get("owners") or [{}])[0]
        out.append({**row, "symbol": client.display_symbol(row), "owner_cik": owner.get("owner_cik"), "owner_name": owner.get("owner_name"),
                    "owner_title": owner.get("title"), "owner_relationship": owner.get("relationship"), "is_planned": row.get("is_10b5_1")})
    return out


QuantsetInsiderTradingFetcher = make_fetcher(
    "QuantsetInsiderTradingFetcher", QuantsetInsiderTradingQueryParams, QuantsetInsiderTradingData, _insiders,
    doc="Insider purchases, sales and grants reported to the SEC.")


class QuantsetInstitutionalOwnershipQueryParams(InstitutionalOwnershipQueryParams):
    """QuantSet institutional holders of a stock, from 13F filings.

    Source: https://quantset.dev/docs/api/institutional-ownership
    """

    year: int | None = Field(default=None, description="Report year. The latest by default.")
    as_of: dateType | None = Field(default=None, description="Point in time. Uses only filings made on or before this date.")
    limit: int = Field(default=50, description="Number of holders, largest first, up to 500.")


class QuantsetInstitutionalOwnershipData(InstitutionalOwnershipData):
    """One institution's position in the stock."""

    __alias_dict__ = {"cik": "manager_cik", "date": "report_date", "value": "market_value_usd"}

    holder: str | None = Field(default=None, description="Name of the institution.")
    filing_date: dateType | None = Field(default=None, description="Date the position was filed.")
    shares: float | None = Field(default=None, description="Shares held.")
    value: float | None = Field(default=None, description="Value of the position in US dollars.")
    portfolio_weight: float | None = Field(default=None, description="Share of the holder's portfolio, as a normalized percent.", json_schema_extra=PERCENT)
    prior_shares: float | None = Field(default=None, description="Shares held one quarter earlier.")
    shares_change: float | None = Field(default=None, description="Change in shares from the prior quarter.")
    shares_change_percent: float | None = Field(default=None, description="Change in shares, as a normalized percent.", json_schema_extra=PERCENT)
    position_change: str | None = Field(default=None, description="new, increased, decreased, unchanged or closed.")


async def _institutions(query, credentials) -> list[dict]:
    rows = await client.rows("/api/v1/institutional-ownership", {"ticker": client.symbols(query.symbol)[0], "year": query.year,
                                                                "as_of": query.as_of, "limit": min(query.limit, 500)}, credentials)
    return [{**row, "symbol": client.display_symbol(row), "portfolio_weight": client.ratio(row.get("portfolio_weight_pct")),
             "shares_change": row.get("shares_change_qoq"), "shares_change_percent": client.ratio(row.get("shares_change_qoq_pct"))}
            for row in client.require(rows, "holders")]


QuantsetInstitutionalOwnershipFetcher = make_fetcher(
    "QuantsetInstitutionalOwnershipFetcher", QuantsetInstitutionalOwnershipQueryParams, QuantsetInstitutionalOwnershipData, _institutions,
    doc="The institutions that hold a stock and how each position changed.")


class QuantsetGovernmentTradesQueryParams(GovernmentTradesQueryParams):
    """QuantSet stock trades disclosed by members of the US Congress.

    Source: https://quantset.dev/docs/api/politician-trades
    """

    representative: str | None = Field(default=None, description="Name of one member.")


class QuantsetGovernmentTradesData(GovernmentTradesData):
    """QuantSet congressional trade disclosure."""

    __alias_dict__ = {"date": "disclosure_date", "representative": "politician", "link": "disclosure_url"}

    chamber: str | None = Field(default=None, description="House or Senate.")
    party: str | None = Field(default=None, description="Party of the member.")
    state: str | None = Field(default=None, description="State the member represents.")
    transaction_type: str | None = Field(default=None, description="Purchase, sale or the kind of report.")
    amount_range: str | None = Field(default=None, description="The disclosed dollar range.")
    amount_low: float | None = Field(default=None, description="Low end of the range.")
    amount_high: float | None = Field(default=None, description="High end of the range.")
    link: str | None = Field(default=None, description="Address of the disclosure.")


async def _congress(query, credentials) -> list[dict]:
    chamber = {"house": "House", "senate": "Senate"}.get(query.chamber)
    rows = await client.rows("/api/v1/politician-trades", {"ticker": query.symbol, "politician": query.representative, "chamber": chamber,
                                                          "limit": min(query.limit or 100, 500)}, credentials)
    return [{**row, "symbol": row.get("symbol") or client.display_symbol(row)} for row in client.require(rows, "disclosures")]


QuantsetGovernmentTradesFetcher = make_fetcher(
    "QuantsetGovernmentTradesFetcher", QuantsetGovernmentTradesQueryParams, QuantsetGovernmentTradesData, _congress,
    doc="Stock trades disclosed by members of the House and Senate.")


class QuantsetShortVolumeQueryParams(ShortVolumeQueryParams):
    """QuantSet daily short-sale volume reported to FINRA.

    Source: https://quantset.dev/docs/api/short-interest
    """

    days: int = Field(default=30, description="Number of trading days, up to 252.")


class QuantsetShortVolumeData(ShortVolumeData):
    """QuantSet short-sale volume for one trading day."""

    __alias_dict__ = {"market": "markets"}

    symbol: str | None = Field(default=None, description="Symbol of the listing.")
    short_volume_percent: float | None = Field(default=None, description="Short volume as a share of total volume, as a normalized percent.", json_schema_extra=PERCENT)


async def _short(query, credentials) -> list[dict]:
    rows = await client.rows("/api/v1/short-interest", {"ticker": client.symbols(query.symbol)[0], "days": min(query.days, 252)}, credentials)
    whole = lambda value: None if value is None else int(round(value))  # noqa: E731
    return [{**row, "symbol": client.display_symbol(row), "short_volume_percent": client.ratio(row.get("short_volume_ratio_pct")),
             "short_volume": whole(row.get("short_volume")), "short_exempt_volume": whole(row.get("short_exempt_volume")),
             "total_volume": whole(row.get("total_volume"))} for row in client.require(rows, "short volume")]


QuantsetShortVolumeFetcher = make_fetcher(
    "QuantsetShortVolumeFetcher", QuantsetShortVolumeQueryParams, QuantsetShortVolumeData, _short,
    doc="Daily short-sale volume against total volume.")

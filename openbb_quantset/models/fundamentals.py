"""Company financials: the three statements, ratios, key metrics and share counts."""

from __future__ import annotations

from datetime import date as dateType
from typing import Literal

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.standard_models.balance_sheet import BalanceSheetData, BalanceSheetQueryParams
from openbb_core.provider.standard_models.cash_flow import CashFlowStatementData, CashFlowStatementQueryParams
from openbb_core.provider.standard_models.financial_ratios import FinancialRatiosData, FinancialRatiosQueryParams
from openbb_core.provider.standard_models.income_statement import IncomeStatementData, IncomeStatementQueryParams
from openbb_core.provider.standard_models.key_metrics import KeyMetricsData, KeyMetricsQueryParams
from openbb_core.provider.standard_models.share_statistics import ShareStatisticsData, ShareStatisticsQueryParams
from pydantic import Field

from openbb_quantset.models.reference import SnapshotFields, snapshots
from openbb_quantset.utils import client
from openbb_quantset.utils.build import MULTI, PERCENT, make_fetcher

PERIODS = {"annual": "annual", "quarter": "quarterly"}


def _money(text: str):
    return Field(default=None, description=text)


META = {
    "symbol": "Symbol of the company.",
    "currency": "Currency the statement is reported in.",
    "period_start": "First day of the reporting period.",
    "filing_date": "Date the statement became public.",
    "form": "Filing the figures come from, for example 10-K.",
    "accession": "SEC accession number of the filing.",
    "period_basis": "How the period was measured, for example annual or instant.",
}


def _meta(name: str):
    """A fresh field for one of the columns every statement row carries beside its line items."""
    return Field(default=None, description=META[name])


class QuantsetIncomeStatementQueryParams(IncomeStatementQueryParams):
    """QuantSet income statement, standardized from company filings.

    Source: https://quantset.dev/docs/api/financial-statements
    """

    __json_schema_extra__ = {**MULTI, "period": {"choices": ["annual", "quarter"]}}

    period: Literal["annual", "quarter"] = Field(default="annual", description="Annual or quarterly statements.")
    as_of: dateType | None = Field(
        default=None,
        description="Point in time. Returns only statements filed on or before this date, so a backtest sees no later data.",
    )


class QuantsetIncomeStatementData(IncomeStatementData):
    """QuantSet income statement."""

    __alias_dict__ = {"total_revenue": "revenue", "income_tax_expense": "income_taxes", "diluted_earnings_per_share": "reported_diluted_eps",
                      "total_pre_tax_income": "pretax_income"}

    symbol: str | None = _meta("symbol")
    currency: str | None = _meta("currency")
    period_start: dateType | None = _meta("period_start")
    filing_date: dateType | None = _meta("filing_date")
    form: str | None = _meta("form")
    accession: str | None = _meta("accession")
    total_revenue: float | None = _money("Revenue.")
    cost_of_revenue: float | None = _money("Cost of revenue.")
    gross_profit: float | None = _money("Gross profit.")
    operating_income: float | None = _money("Operating income.")
    interest_expense: float | None = _money("Interest expense.")
    total_pre_tax_income: float | None = _money("Income before taxes.")
    income_tax_expense: float | None = _money("Income taxes.")
    net_income: float | None = _money("Net income.")
    ebitda: float | None = _money("Earnings before interest, taxes, depreciation and amortization.")
    weighted_average_basic_shares: float | None = _money("Weighted average basic shares.")
    weighted_average_diluted_shares: float | None = _money("Weighted average diluted shares.")
    diluted_earnings_per_share: float | None = _money("Diluted earnings per share, as reported.")


class QuantsetBalanceSheetQueryParams(BalanceSheetQueryParams):
    """QuantSet balance sheet, standardized from company filings.

    Source: https://quantset.dev/docs/api/financial-statements
    """

    __json_schema_extra__ = {**MULTI, "period": {"choices": ["annual", "quarter"]}}

    period: Literal["annual", "quarter"] = Field(default="annual", description="Annual or quarterly statements.")
    as_of: dateType | None = Field(
        default=None,
        description="Point in time. Returns only statements filed on or before this date, so a backtest sees no later data.",
    )


class QuantsetBalanceSheetData(BalanceSheetData):
    """QuantSet balance sheet."""

    __alias_dict__ = {"cash_and_cash_equivalents": "cash_and_equivalents", "total_shareholders_equity": "total_equity",
                      "short_term_debt": "current_portion_long_term_debt"}

    symbol: str | None = _meta("symbol")
    currency: str | None = _meta("currency")
    filing_date: dateType | None = _meta("filing_date")
    form: str | None = _meta("form")
    accession: str | None = _meta("accession")
    cash_and_cash_equivalents: float | None = _money("Cash and cash equivalents.")
    total_current_assets: float | None = _money("Total current assets.")
    total_assets: float | None = _money("Total assets.")
    total_current_liabilities: float | None = _money("Total current liabilities.")
    total_liabilities: float | None = _money("Total liabilities.")
    total_shareholders_equity: float | None = _money("Shareholders' equity.")
    minority_interest: float | None = _money("Noncontrolling interest.")
    notes_payable: float | None = _money("Notes payable.")
    short_term_debt: float | None = _money("Current portion of long-term debt.")
    long_term_debt: float | None = _money("Long-term debt, excluding the current portion.")
    convertible_debt: float | None = _money("Convertible debt.")
    shares_outstanding: float | None = _money("Shares outstanding at the balance sheet date.")
    book_value_per_share: float | None = _money("Book value per share.")


class QuantsetCashFlowStatementQueryParams(CashFlowStatementQueryParams):
    """QuantSet cash flow statement, standardized from company filings.

    Source: https://quantset.dev/docs/api/financial-statements
    """

    __json_schema_extra__ = {**MULTI, "period": {"choices": ["annual", "quarter"]}}

    period: Literal["annual", "quarter"] = Field(default="annual", description="Annual or quarterly statements.")
    as_of: dateType | None = Field(
        default=None,
        description="Point in time. Returns only statements filed on or before this date, so a backtest sees no later data.",
    )


class QuantsetCashFlowStatementData(CashFlowStatementData):
    """QuantSet cash flow statement."""

    __alias_dict__ = {"net_cash_from_operating_activities": "operating_cash_flow", "capital_expenditure": "capex",
                      "net_cash_from_investing_activities": "investing_cash_flow", "net_cash_from_financing_activities": "financing_cash_flow",
                      "net_change_in_cash_and_equivalents": "net_change_in_cash_and_equivalents"}

    symbol: str | None = _meta("symbol")
    currency: str | None = _meta("currency")
    filing_date: dateType | None = _meta("filing_date")
    form: str | None = _meta("form")
    accession: str | None = _meta("accession")
    period_basis: str | None = _meta("period_basis")
    net_cash_from_operating_activities: float | None = _money("Cash from operating activities.")
    capital_expenditure: float | None = _money("Capital expenditure.")
    free_cash_flow: float | None = _money("Operating cash flow less capital expenditure.")
    dividends_paid: float | None = _money("Dividends paid.")
    net_cash_from_investing_activities: float | None = _money("Cash from investing activities.")
    net_cash_from_financing_activities: float | None = _money("Cash from financing activities.")
    net_change_in_cash_and_equivalents: float | None = _money("Change in cash over the period.")
    cash_at_beginning_of_period: float | None = _money("Cash at the start of the period.")
    cash_at_end_of_period: float | None = _money("Cash at the end of the period.")


def _statement(kind: str):
    async def extract(query, credentials) -> list[dict]:
        items = client.symbols(query.symbol)
        per = min(query.limit or 5, 40)
        rows: list[dict] = []
        for start in range(0, len(items), 100):
            rows += await client.records(
                f"/api/v1/financial-statements/{kind}",
                {"tickers": ",".join(items[start:start + 100]), "period": PERIODS[query.period], "limit_per_instrument": per, "as_of": query.as_of},
                credentials, limit=per * len(items[start:start + 100]), limit_param=False,
            )
        return client.require(rows, "statements")

    def shape(query, rows: list[dict]) -> list[dict]:
        out = []
        for row in rows:
            flat = {key: value for key, value in row.items() if key not in ("values", "concepts", "quality_issues")}
            flat.update(row.get("values") or {})
            flat.update(client.fiscal(row))
            flat.update(symbol=client.display_symbol(row), period_ending=row.get("period_end"), filing_date=row.get("available_at"))
            out.append(flat)
        return sorted(out, key=lambda item: (item["symbol"] or "", str(item["period_ending"])), reverse=True)

    return extract, shape


QuantsetIncomeStatementFetcher = make_fetcher(
    "QuantsetIncomeStatementFetcher", QuantsetIncomeStatementQueryParams, QuantsetIncomeStatementData, *_statement("income"),
    doc="Income statements for 36,000+ companies, with the filing each row came from.")
QuantsetBalanceSheetFetcher = make_fetcher(
    "QuantsetBalanceSheetFetcher", QuantsetBalanceSheetQueryParams, QuantsetBalanceSheetData, *_statement("balance_sheet"),
    doc="Balance sheets for 36,000+ companies, with the filing each row came from.")
QuantsetCashFlowStatementFetcher = make_fetcher(
    "QuantsetCashFlowStatementFetcher", QuantsetCashFlowStatementQueryParams, QuantsetCashFlowStatementData, *_statement("cash_flow"),
    doc="Cash flow statements for 36,000+ companies, with the filing each row came from.")


# --- ratios and metrics ----------------------------------------------------------------------------

RATIO_FIELDS = {
    "gross_margin": "gross_margin_pct", "operating_margin": "operating_margin_pct", "net_margin": "net_margin_pct",
    "return_on_equity": "roe_pct", "return_on_assets": "roa_pct", "return_on_invested_capital": "roic_pct",
    "fcf_yield": "fcf_yield_pct", "payout_ratio": "payout_ratio_pct", "revenue_growth": "rev_growth_yoy_pct",
    "operating_income_growth": "operating_income_growth_yoy_pct", "ebitda_growth": "ebitda_growth_yoy_pct",
    "net_income_growth": "net_income_growth_yoy_pct", "eps_growth": "eps_growth_yoy_pct", "fcf_growth": "fcf_growth_yoy_pct",
    "book_value_growth": "book_value_growth_yoy_pct",
}


def _pct(text: str):
    return Field(default=None, description=text + ", as a normalized percent.", json_schema_extra=PERCENT)


class _Metrics(Data):
    """The ratio fields shared by FinancialRatios and KeyMetrics."""

    filing_date: dateType | None = Field(default=None, description="Date the underlying statement became public.")
    price: float | None = Field(default=None, description="Share price used for the valuation ratios.")
    enterprise_value: float | None = Field(default=None, description="Enterprise value.")
    pe_ratio: float | None = Field(default=None, description="Price to earnings.")
    pb_ratio: float | None = Field(default=None, description="Price to book.")
    ps_ratio: float | None = Field(default=None, description="Price to sales.")
    ev_to_ebitda: float | None = Field(default=None, description="Enterprise value to EBITDA.")
    ev_to_revenue: float | None = Field(default=None, description="Enterprise value to revenue.")
    peg_ratio: float | None = Field(default=None, description="Price/earnings to growth.")
    gross_margin: float | None = _pct("Gross margin")
    operating_margin: float | None = _pct("Operating margin")
    net_margin: float | None = _pct("Net margin")
    return_on_equity: float | None = _pct("Return on equity")
    return_on_assets: float | None = _pct("Return on assets")
    return_on_invested_capital: float | None = _pct("Return on invested capital")
    fcf_yield: float | None = _pct("Free cash flow yield")
    payout_ratio: float | None = _pct("Dividends as a share of earnings")
    revenue_growth: float | None = _pct("Revenue growth year over year")
    operating_income_growth: float | None = _pct("Operating income growth year over year")
    ebitda_growth: float | None = _pct("EBITDA growth year over year")
    net_income_growth: float | None = _pct("Net income growth year over year")
    eps_growth: float | None = _pct("Earnings per share growth year over year")
    fcf_growth: float | None = _pct("Free cash flow growth year over year")
    book_value_growth: float | None = _pct("Book value growth year over year")
    asset_turnover: float | None = Field(default=None, description="Revenue divided by average assets.")
    inventory_turnover: float | None = Field(default=None, description="Cost of revenue divided by average inventory.")
    receivables_turnover: float | None = Field(default=None, description="Revenue divided by average receivables.")
    days_sales_outstanding: float | None = Field(default=None, description="Average days to collect a sale.")
    current_ratio: float | None = Field(default=None, description="Current assets divided by current liabilities.")
    quick_ratio: float | None = Field(default=None, description="Liquid assets divided by current liabilities.")
    cash_ratio: float | None = Field(default=None, description="Cash divided by current liabilities.")
    debt_to_equity: float | None = Field(default=None, description="Debt divided by equity.")
    debt_to_assets: float | None = Field(default=None, description="Debt divided by assets.")
    interest_coverage: float | None = Field(default=None, description="Operating income divided by interest expense.")
    diluted_eps: float | None = Field(default=None, description="Diluted earnings per share.")
    book_value_per_share: float | None = Field(default=None, description="Book value per share.")
    fcf_per_share: float | None = Field(default=None, description="Free cash flow per share.")


class QuantsetFinancialRatiosQueryParams(FinancialRatiosQueryParams):
    """QuantSet historical financial ratios.

    Source: https://quantset.dev/docs/api/financial-metrics
    """

    __json_schema_extra__ = {**MULTI, "period": {"choices": ["annual", "quarter", "ttm"]}}

    period: Literal["annual", "quarter", "ttm"] = Field(default="annual", description="Annual, quarterly or trailing twelve months.")
    as_of: dateType | None = Field(default=None, description="Point in time. Uses only statements filed on or before this date.")


class QuantsetFinancialRatiosData(_Metrics, FinancialRatiosData):
    """QuantSet valuation, profitability, efficiency, liquidity and leverage ratios for each period."""

    currency: str | None = Field(default=None, description="Currency of the underlying statement.")
    market_cap: float | None = Field(default=None, description="Market capitalization.")


class QuantsetKeyMetricsQueryParams(KeyMetricsQueryParams):
    """QuantSet key metrics as of the latest trading day.

    Source: https://quantset.dev/docs/api/snapshots
    """

    __json_schema_extra__ = MULTI


class QuantsetKeyMetricsData(SnapshotFields, KeyMetricsData):
    """QuantSet key metrics: valuation, profitability, growth and trend on trailing twelve-month figures."""

    __alias_dict__ = {"period_ending": "fundamentals_as_of"}


async def _key_metrics(query, credentials) -> list[dict]:
    rows = client.require(await snapshots(query.symbol, credentials), "metrics")
    return [{**row, "currency": row.get("financial_currency") or row.get("currency")} for row in rows]


async def _metrics(query, credentials) -> list[dict]:
    period = {"quarter": "quarterly"}.get(query.period, query.period)
    limit = min(getattr(query, "limit", None) or 12, 60)

    async def one(symbol: str) -> list[dict]:
        return await client.rows("/api/v1/financial-metrics", {"ticker": symbol, "period": period, "limit": limit,
                                                              "as_of": getattr(query, "as_of", None)}, credentials)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "metrics")
    out = []
    for row in rows:
        item = {**row, **client.fiscal(row), "symbol": client.display_symbol(row), "period_ending": row.get("report_period")}
        for name, source in RATIO_FIELDS.items():
            item[name] = client.ratio(row.get(source))
        out.append(item)
    return out


QuantsetFinancialRatiosFetcher = make_fetcher(
    "QuantsetFinancialRatiosFetcher", QuantsetFinancialRatiosQueryParams, QuantsetFinancialRatiosData, _metrics,
    doc="Valuation, margins, returns, turnover, liquidity and leverage for each reporting period.")
QuantsetKeyMetricsFetcher = make_fetcher(
    "QuantsetKeyMetricsFetcher", QuantsetKeyMetricsQueryParams, QuantsetKeyMetricsData, _key_metrics,
    doc="The headline valuation and profitability figures for a company.")


# --- share counts ----------------------------------------------------------------------------------

class QuantsetShareStatisticsQueryParams(ShareStatisticsQueryParams):
    """QuantSet shares outstanding, as reported on the cover of each filing.

    Source: https://quantset.dev/docs/api/shares-outstanding
    """

    __json_schema_extra__ = MULTI

    limit: int = Field(default=1, description="Number of reports, newest first. 1 returns the latest count.")


class QuantsetShareStatisticsData(ShareStatisticsData):
    """QuantSet reported share count."""

    __alias_dict__ = {"date": "as_of_date", "outstanding_shares": "shares_outstanding"}

    filing_date: dateType | None = Field(default=None, description="Date the count became public.")
    form: str | None = Field(default=None, description="Filing the count comes from.")
    accession: str | None = Field(default=None, description="SEC accession number of the filing.")


async def _shares(query, credentials) -> list[dict]:
    async def one(symbol: str) -> list[dict]:
        return await client.records("/api/v1/shares-outstanding", {"ticker": symbol}, credentials, limit=query.limit)

    rows = client.require(await client.per_symbol(client.symbols(query.symbol), one), "share counts")
    return [{**row, "symbol": client.display_symbol(row), "filing_date": row.get("knowledge_date")} for row in rows]


QuantsetShareStatisticsFetcher = make_fetcher(
    "QuantsetShareStatisticsFetcher", QuantsetShareStatisticsQueryParams, QuantsetShareStatisticsData, _shares,
    doc="Shares outstanding from the cover page of each filing.")

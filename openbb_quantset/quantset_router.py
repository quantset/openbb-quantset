"""obb.quantset: the datasets QuantSet has that OpenBB has no standard command for."""

from openbb_core.app.model.command_context import CommandContext
from openbb_core.app.model.example import APIEx
from openbb_core.app.model.obbject import OBBject
from openbb_core.app.provider_interface import ExtraParams, ProviderChoices, StandardParams
from openbb_core.app.query import Query
from openbb_core.app.router import Router

router = Router(prefix="", description="QuantSet research datasets: risk, filings text, guidance, ownership and macro.")

COMMANDS = (
    # command name, model, what it does, example parameters
    ("drawdowns", "QsDrawdowns", "How far a listing sits below its peak on each day.", {"symbol": "AAPL", "start_date": "2020-01-01"}),
    ("total_return", "QsTotalReturn", "A total return series with dividends reinvested.", {"symbol": "AAPL"}),
    ("correlations", "QsCorrelations", "Correlation of daily returns across stocks, ETFs, indices and crypto.", {"symbol": "NVDA,AAPL,crypto:BTCUSDT"}),
    ("historical_pe", "QsHistoricalPe", "Trailing price to earnings through time, with no look-ahead.", {"symbol": "AAPL"}),
    ("revenue_segments", "QsRevenueSegments", "Revenue by business segment.", {"symbol": "NVDA"}),
    ("employees", "QsEmployees", "Employee count by year.", {"symbol": "NVDA"}),
    ("pay_versus_performance", "QsPayVersusPerformance", "Executive pay against shareholder return.", {"symbol": "NVDA"}),
    ("insider_activity", "QsInsiderActivity", "Count of insider buys and sells over a window.", {"symbol": "NVDA"}),
    ("analyst_ratings", "QsAnalystRatings", "Analyst rank and factor grades over time.", {"symbol": "NVDA"}),
    ("filing_search", "QsFilingSearch", "Search inside a company's SEC filings, with a citation for each passage.", {"symbol": "NVDA", "query": "data center"}),
    ("filing_sections", "QsFilingSections", "Read one section of a 10-K, 10-Q or 8-K as plain text.", {"symbol": "NVDA", "form": "10-K", "item": "1A"}),
    ("guidance", "QsGuidance", "Forward guidance from earnings releases.", {"symbol": "NVDA"}),
    ("ipo_filings", "QsIpoFilings", "Companies that have filed to go public.", {}),
    ("manager_portfolio", "QsManagerPortfolio", "The 13F portfolio of an investment manager.", {"manager": "Berkshire"}),
    ("central_bank_rates", "QsCentralBankRates", "Policy rates of the major central banks.", {}),
    ("macro_indicators", "QsMacroIndicators", "History for economic series such as CPI and unemployment.", {"symbol": "UNRATE,CPIAUCSL"}),
    ("macro_search", "QsMacroSearch", "Find an economic series by name.", {"query": "rate"}),
)


def _command(name: str, model: str, summary: str, example: dict):
    async def command(
        cc: CommandContext,
        provider_choices: ProviderChoices,
        standard_params: StandardParams,
        extra_params: ExtraParams,
    ) -> OBBject:
        return await OBBject.from_query(Query(**locals()))

    command.__name__ = name
    command.__qualname__ = name
    command.__doc__ = summary
    return router.command(model=model, examples=[APIEx(parameters={**example, "provider": "quantset"})])(command)


for _name, _model, _summary, _example in COMMANDS:
    globals()[_name] = _command(_name, _model, _summary, _example)

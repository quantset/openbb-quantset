"""Every model the provider registers returns documented, correctly shaped data."""

from __future__ import annotations

import asyncio
from datetime import date

import pytest
from openbb_core.provider.abstract.fetcher import Fetcher

import openbb_quantset
from openbb_quantset import OWN, STANDARD, quantset_provider

# One request per model. A model without a row here fails test_every_model_is_exercised.
CASES = {
    "EquityHistorical": {"symbol": "AAPL"}, "EtfHistorical": {"symbol": "AAPL"}, "IndexHistorical": {"symbol": "SPX"},
    "CryptoHistorical": {"symbol": "BTC-USDT"}, "CurrencyHistorical": {"symbol": "EURUSD"}, "EquityQuote": {"symbol": "NVDA,MSFT"},
    "MarketSnapshots": {}, "HistoricalMarketCap": {"symbol": "AAPL"}, "EquitySearch": {"query": "nvidia"}, "EtfSearch": {"query": "ivv"},
    "CryptoSearch": {"query": "btc"}, "EquityInfo": {"symbol": "NVDA"}, "EquityPeers": {"symbol": "NVDA"}, "EquityScreener": {"min_roic": 15},
    "PricePerformance": {"symbol": "NVDA"}, "EtfPricePerformance": {"symbol": "NVDA"},
    "IncomeStatement": {"symbol": "NVDA"}, "BalanceSheet": {"symbol": "NVDA"}, "CashFlowStatement": {"symbol": "NVDA"},
    "FinancialRatios": {"symbol": "NVDA"}, "KeyMetrics": {"symbol": "NVDA"}, "ShareStatistics": {"symbol": "NVDA"},
    "ForwardEpsEstimates": {"symbol": "NVDA"}, "ForwardSalesEstimates": {"symbol": "NVDA"}, "PriceTargetConsensus": {"symbol": "NVDA"},
    "HistoricalEps": {"symbol": "NVDA"}, "CalendarEarnings": {}, "HistoricalDividends": {"symbol": "AAPL"},
    "HistoricalSplits": {"symbol": "NVDA"}, "CalendarDividend": {}, "CalendarSplits": {},
    "InsiderTrading": {"symbol": "NVDA"}, "InstitutionalOwnership": {"symbol": "NVDA"}, "GovernmentTrades": {}, "ShortVolume": {"symbol": "NVDA"},
    "EtfInfo": {"symbol": "IVV"}, "EtfHoldings": {"symbol": "IVV"}, "EtfEquityExposure": {"symbol": "NVDA"},
    "CompanyFilings": {"symbol": "NVDA"}, "CompanyNews": {"symbol": "NVDA"}, "WorldNews": {}, "OptionsChains": {"symbol": "NVDA"},
    "TreasuryRates": {}, "YieldCurve": {},
    "QsDrawdowns": {"symbol": "AAPL", "start_date": "2026-10-02"}, "QsTotalReturn": {"symbol": "AAPL"},
    "QsCorrelations": {"symbol": "NVDA,AAPL"}, "QsHistoricalPe": {"symbol": "AAPL"}, "QsRevenueSegments": {"symbol": "NVDA"},
    "QsEmployees": {"symbol": "NVDA"}, "QsPayVersusPerformance": {"symbol": "NVDA"}, "QsInsiderActivity": {"symbol": "NVDA"},
    "QsAnalystRatings": {"symbol": "NVDA"}, "QsFilingSearch": {"symbol": "NVDA", "query": "data center"},
    "QsFilingSections": {"symbol": "NVDA", "item": "1A"}, "QsGuidance": {"symbol": "NVDA"}, "QsIpoFilings": {},
    "QsManagerPortfolio": {"manager": "Example"}, "QsCentralBankRates": {}, "QsMacroIndicators": {"symbol": "CPIAUCSL"},
    "QsMacroSearch": {"query": "rate"},
}
FETCHERS = {**STANDARD, **OWN}


def fetch(model: str, **params):
    result = asyncio.run(FETCHERS[model].fetch_data(params, {}))
    return getattr(result, "result", result)


def test_every_model_is_exercised():
    assert set(CASES) == set(FETCHERS) == set(quantset_provider.fetcher_dict)
    assert quantset_provider.credentials == ["quantset_api_key"]


@pytest.mark.parametrize("model", sorted(CASES))
def test_model_returns_documented_data(api, model):
    fetcher = FETCHERS[model]
    assert issubclass(fetcher, Fetcher) and fetcher.require_credentials is False, "the sandbox key works with no signup"
    assert fetcher.__doc__ and fetcher.query_params_type.__doc__ and "Source: https://quantset.dev/docs/" in fetcher.query_params_type.__doc__
    data_type = fetcher.data_type
    for name, field in {**fetcher.query_params_type.model_fields, **data_type.model_fields}.items():
        assert field.description, f"{model}.{name} has no description"
    result = fetch(model, **CASES[model])
    if model == "OptionsChains":
        assert len(result.contract_symbol) == 2 and result.option_type == ["call", "put"]
        return
    assert result, f"{model} returned nothing"
    declared = set(data_type.model_fields) | set(data_type.model_computed_fields)  # OpenBB computes a few itself
    for row in result:
        assert isinstance(row, data_type)
        assert set(row.model_dump()) <= declared, f"{model} returned an undocumented field"
    assert api, "the model made a request"


def test_percents_are_fractions_and_billions_are_units(api):
    holding = fetch("EtfHoldings", symbol="IVV")[0]
    assert 0 < holding.weight < 1, "weights follow OpenBB's normalized percent"
    profile = fetch("EquityInfo", symbol="NVDA")[0]
    assert profile.market_cap > 1e9 and (profile.net_margin is None or abs(profile.net_margin) < 5)
    assert fetch("TreasuryRates")[0].year_10 < 1
    chain = fetch("OptionsChains", symbol="NVDA")
    assert chain.implied_volatility == [0.4, 0.42] and chain.underlying_symbol == ["NVDA", "NVDA"]
    eps = fetch("HistoricalEps", symbol="NVDA")[0]
    assert eps.surprise_percent is None or abs(eps.surprise_percent) < 5


def test_statements_carry_the_filing_they_came_from(api):
    rows = fetch("BalanceSheet", symbol="NVDA", period="quarter", limit=2, as_of="2026-01-01")
    path, sent = api[-1]
    assert path == "/api/v1/financial-statements/balance_sheet"
    assert sent == {"tickers": "NVDA", "period": "quarterly", "limit_per_instrument": 2, "as_of": "2026-01-01"}, "no limit parameter is sent"
    row = rows[0]
    assert row.symbol == "NVDA" and isinstance(row.period_ending, date) and row.total_assets and row.accession and row.form


def test_symbols_are_shaped_for_each_market(api):
    fetch("CryptoHistorical", symbol="BTC-USDT")
    assert api[-1][1]["ticker"] == "crypto:BTCUSDT"
    fetch("IndexHistorical", symbol="SPX")
    assert api[-1][1]["ticker"] == "index:SPX"
    fetch("CurrencyHistorical", symbol="EURUSD,GBP")
    assert api[-1][1]["base_currency"] == "EUR,GBP"
    with pytest.raises(ValueError, match="against the US dollar"):
        fetch("CurrencyHistorical", symbol="EURJPY")
    fetch("EquityQuote", symbol="nvda, us:msft")
    assert api[-1][1]["tickers"] == "NVDA,us:MSFT"


def test_package_metadata_names_the_entry_points():
    import tomllib
    from pathlib import Path

    project = tomllib.loads((Path(openbb_quantset.__file__).parents[1] / "pyproject.toml").read_text())["project"]
    assert project["entry-points"]["openbb_provider_extension"] == {"quantset": "openbb_quantset:quantset_provider"}
    assert project["entry-points"]["openbb_core_extension"] == {"quantset": "openbb_quantset.quantset_router:router"}
    from openbb_quantset.quantset_router import COMMANDS

    assert {model for _, model, _, _ in COMMANDS} == set(OWN), "every QuantSet-only model has an obb.quantset command"

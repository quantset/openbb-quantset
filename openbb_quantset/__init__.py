"""QuantSet provider for OpenBB.

Standard OpenBB commands (obb.equity, obb.etf, obb.index, obb.crypto, obb.currency, obb.derivatives,
obb.news, obb.fixedincome) take provider="quantset". Datasets with no OpenBB standard are under obb.quantset.
"""

from openbb_core.provider.abstract.provider import Provider

from openbb_quantset.models import actions, estimates, etf, extras, fundamentals, market, ownership, prices, reference

STANDARD = {
    # prices
    "EquityHistorical": prices.QuantsetEquityHistoricalFetcher,
    "EtfHistorical": prices.QuantsetEquityHistoricalFetcher,
    "IndexHistorical": prices.QuantsetIndexHistoricalFetcher,
    "CryptoHistorical": prices.QuantsetCryptoHistoricalFetcher,
    "CurrencyHistorical": prices.QuantsetCurrencyHistoricalFetcher,
    "EquityQuote": prices.QuantsetEquityQuoteFetcher,
    "MarketSnapshots": prices.QuantsetMarketSnapshotsFetcher,
    "HistoricalMarketCap": prices.QuantsetHistoricalMarketCapFetcher,
    # search and profile
    "EquitySearch": reference.QuantsetEquitySearchFetcher,
    "EtfSearch": reference.QuantsetEtfSearchFetcher,
    "CryptoSearch": reference.QuantsetCryptoSearchFetcher,
    "EquityInfo": reference.QuantsetEquityInfoFetcher,
    "EquityPeers": reference.QuantsetEquityPeersFetcher,
    "EquityScreener": reference.QuantsetEquityScreenerFetcher,
    "PricePerformance": reference.QuantsetRecentPerformanceFetcher,
    "EtfPricePerformance": reference.QuantsetRecentPerformanceFetcher,
    # financials
    "IncomeStatement": fundamentals.QuantsetIncomeStatementFetcher,
    "BalanceSheet": fundamentals.QuantsetBalanceSheetFetcher,
    "CashFlowStatement": fundamentals.QuantsetCashFlowStatementFetcher,
    "FinancialRatios": fundamentals.QuantsetFinancialRatiosFetcher,
    "KeyMetrics": fundamentals.QuantsetKeyMetricsFetcher,
    "ShareStatistics": fundamentals.QuantsetShareStatisticsFetcher,
    # estimates and earnings
    "ForwardEpsEstimates": estimates.QuantsetForwardEpsEstimatesFetcher,
    "ForwardSalesEstimates": estimates.QuantsetForwardSalesEstimatesFetcher,
    "PriceTargetConsensus": estimates.QuantsetPriceTargetConsensusFetcher,
    "HistoricalEps": estimates.QuantsetHistoricalEpsFetcher,
    "CalendarEarnings": estimates.QuantsetCalendarEarningsFetcher,
    # dividends and splits
    "HistoricalDividends": actions.QuantsetHistoricalDividendsFetcher,
    "HistoricalSplits": actions.QuantsetHistoricalSplitsFetcher,
    "CalendarDividend": actions.QuantsetCalendarDividendFetcher,
    "CalendarSplits": actions.QuantsetCalendarSplitsFetcher,
    # ownership
    "InsiderTrading": ownership.QuantsetInsiderTradingFetcher,
    "InstitutionalOwnership": ownership.QuantsetInstitutionalOwnershipFetcher,
    "GovernmentTrades": ownership.QuantsetGovernmentTradesFetcher,
    "ShortVolume": ownership.QuantsetShortVolumeFetcher,
    # funds
    "EtfInfo": etf.QuantsetEtfInfoFetcher,
    "EtfHoldings": etf.QuantsetEtfHoldingsFetcher,
    "EtfEquityExposure": etf.QuantsetEtfEquityExposureFetcher,
    # filings, news, options, rates
    "CompanyFilings": market.QuantsetCompanyFilingsFetcher,
    "CompanyNews": market.QuantsetCompanyNewsFetcher,
    "WorldNews": market.QuantsetWorldNewsFetcher,
    "OptionsChains": market.QuantsetOptionsChainsFetcher,
    "TreasuryRates": market.QuantsetTreasuryRatesFetcher,
    "YieldCurve": market.QuantsetYieldCurveFetcher,
}

# Reached through obb.quantset.<command>; see quantset_router.py.
OWN = {
    "QsDrawdowns": extras.QsDrawdownsFetcher,
    "QsTotalReturn": extras.QsTotalReturnFetcher,
    "QsCorrelations": extras.QsCorrelationsFetcher,
    "QsHistoricalPe": extras.QsHistoricalPeFetcher,
    "QsRevenueSegments": extras.QsRevenueSegmentsFetcher,
    "QsEmployees": extras.QsEmployeesFetcher,
    "QsPayVersusPerformance": extras.QsPayVersusPerformanceFetcher,
    "QsInsiderActivity": extras.QsInsiderActivityFetcher,
    "QsAnalystRatings": extras.QsAnalystRatingsFetcher,
    "QsFilingSearch": extras.QsFilingSearchFetcher,
    "QsFilingSections": extras.QsFilingSectionsFetcher,
    "QsGuidance": extras.QsGuidanceFetcher,
    "QsIpoFilings": extras.QsIpoFilingsFetcher,
    "QsManagerPortfolio": extras.QsManagerPortfolioFetcher,
    "QsCentralBankRates": extras.QsCentralBankRatesFetcher,
    "QsMacroIndicators": extras.QsMacroIndicatorsFetcher,
    "QsMacroSearch": extras.QsMacroSearchFetcher,
}

quantset_provider = Provider(
    name="quantset",
    website="https://quantset.dev",
    description="QuantSet: prices in 67 countries, financials for 36,000+ companies, SEC filings, ETF look-through, "
                "analyst estimates, options and macro, from one key.",
    credentials=["api_key"],
    fetcher_dict={**STANDARD, **OWN},
    repr_name="QuantSet",
    instructions="Works with no key on the sample listings (AAPL, MSFT, NVDA, IVV and five more). For every listing, get a "
                 "free key at https://quantset.dev/signup and set it as credentials.quantset_api_key or the "
                 "QUANTSET_API_KEY environment variable.",
)

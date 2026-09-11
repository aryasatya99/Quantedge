"""
Unit Tests: GenerateResearchAnalysisFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.application.dto.research_analysis_dto import (
    GenerateResearchAnalysisFromHistoricalDataInput,
)
from app.application.use_cases.generate_research_analysis_from_historical_data import (
    GenerateResearchAnalysisFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bar(symbol: str, offset_days: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, 1) + timedelta(days=offset_days),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _bars(symbol: str, n: int) -> list[HistoricalPriceBar]:
    prices = [100.0 + (i % 7) - 3 + i * 0.1 for i in range(n)]
    return [_bar(symbol, i, p) for i, p in enumerate(prices)]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> GenerateResearchAnalysisFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return GenerateResearchAnalysisFromHistoricalDataUseCase(historical_use_case)


class TestGenerateResearchAnalysisFromHistoricalData:
    async def test_available_when_sufficient_historical_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.result.backtest is not None
        assert result.observations_used == 90

    async def test_risk_section_populated_by_default(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.result.risk is not None

    async def test_factor_and_ml_stay_none_when_not_supplied(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.result.factor is None
        assert result.result.ml_comparison is None

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_unavailable_when_insufficient_observations(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 10))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 10
        assert "60" in result.reason

    async def test_unavailable_when_invalid_date_range(self, use_case):
        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 4, 1),
                end_date=date(2026, 1, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE


class TestBenchmarkSection:
    async def test_benchmark_omitted_when_not_requested(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.result.benchmark is None
        assert result.benchmark_reason is None

    async def test_benchmark_populated_when_symbol_supplied(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))
        provider.set_bars("SPY", _bars("SPY", 90))

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
                benchmark_symbol="SPY",
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.benchmark is not None
        assert isinstance(result.result.benchmark.beta, float)
        assert result.benchmark_reason is None
        # Primary request stays AVAILABLE and other sections are unaffected.
        assert result.result.backtest is not None

    async def test_benchmark_unavailable_reason_when_symbol_has_no_data_but_main_result_stays_available(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _bars("AAPL", 90))
        provider.mark_unavailable("SPY")

        result = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
                benchmark_symbol="SPY",
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.result.benchmark is None
        assert result.benchmark_reason is not None

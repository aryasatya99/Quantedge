"""
Integration Test: Generic Factor Model consuming Historical Market Data infra

Membuktikan bahwa AnalyzeFactorModelUseCase bisa meresolusi return
series SUNGGUHAN lewat GetReturnSeriesUseCase (historical market data
infra) alih-alih membutuhkan client menghitung & mengirim array return
sendiri -- TANPA mengubah kontrak lama (raw asset_returns/factor_returns
tetap didukung, lihat test_factor_model_use_cases.py). Data historis di
sini deterministik (FakeHistoricalMarketDataProvider), BUKAN live
market data.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.application.dto.factor_model_dto import AnalyzeFactorModelInput
from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.factor_model import FactorId, FactorStatus
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

USER_A = uuid.uuid4()


def _bar(symbol: str, day: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


@pytest.fixture
def historical_provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def return_series_use_case(historical_provider) -> GetReturnSeriesUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_market_data_use_case = GetHistoricalMarketDataUseCase(
        historical_repository, historical_provider
    )
    return GetReturnSeriesUseCase(historical_market_data_use_case)


@pytest.fixture
def factor_model_use_case(return_series_use_case) -> AnalyzeFactorModelUseCase:
    return AnalyzeFactorModelUseCase(
        FakeHoldingRepository(), FakeMarketDataRepository(), return_series_use_case
    )


class TestFactorModelConsumesHistoricalData:
    async def test_market_exposure_resolved_from_historical_data(
        self, factor_model_use_case, historical_provider
    ):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        benchmark_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        historical_provider.set_bars(
            "AAPL", [_bar("AAPL", i + 1, p) for i, p in enumerate(asset_prices)]
        )
        historical_provider.set_bars(
            "SPY", [_bar("SPY", i + 1, p) for i, p in enumerate(benchmark_prices)]
        )

        result = await factor_model_use_case.execute(
            AnalyzeFactorModelInput(
                user_id=USER_A,
                factor_ids=[FactorId.MARKET],
                asset_symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                benchmark_symbols={FactorId.MARKET: "SPY"},
            )
        )

        market_factor = result.factors[0]
        assert market_factor.status == FactorStatus.AVAILABLE
        assert market_factor.exposure is not None
        assert market_factor.contribution is not None

    async def test_falls_back_to_unavailable_when_provider_has_no_data(
        self, factor_model_use_case, historical_provider
    ):
        historical_provider.mark_unavailable("AAPL")

        result = await factor_model_use_case.execute(
            AnalyzeFactorModelInput(
                user_id=USER_A,
                factor_ids=[FactorId.MARKET],
                asset_symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                benchmark_symbols={FactorId.MARKET: "SPY"},
            )
        )

        assert result.factors[0].status == FactorStatus.UNAVAILABLE
        assert result.factors[0].reason is not None

    async def test_factor_without_benchmark_mapping_stays_unavailable(
        self, factor_model_use_case, historical_provider
    ):
        historical_provider.set_bars(
            "AAPL", [_bar("AAPL", i + 1, 100 + i) for i in range(10)]
        )

        result = await factor_model_use_case.execute(
            AnalyzeFactorModelInput(
                user_id=USER_A,
                factor_ids=[FactorId.MARKET, FactorId.QUALITY],
                asset_symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                benchmark_symbols={FactorId.MARKET: "SPY"},
            )
        )

        quality_factor = next(f for f in result.factors if f.factor_id == FactorId.QUALITY)
        assert quality_factor.status == FactorStatus.UNAVAILABLE

    async def test_raw_returns_still_work_without_historical_infra(self, factor_model_use_case):
        """Perilaku lama (raw asset_returns/factor_returns) HARUS tetap berfungsi tanpa perubahan."""
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]

        result = await factor_model_use_case.execute(
            AnalyzeFactorModelInput(
                user_id=USER_A,
                factor_ids=[FactorId.MARKET],
                asset_returns=asset_returns,
                factor_returns={FactorId.MARKET: market_returns},
            )
        )

        assert result.factors[0].status == FactorStatus.AVAILABLE

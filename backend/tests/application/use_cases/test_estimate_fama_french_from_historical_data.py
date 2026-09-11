"""
Unit Tests: EstimateFamaFrenchFromHistoricalDataUseCase
"""

from datetime import date
from decimal import Decimal

import pytest

from app.application.dto.fama_french_dto import EstimateFamaFrenchFromHistoricalDataInput
from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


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
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> EstimateFamaFrenchFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return EstimateFamaFrenchFromHistoricalDataUseCase(GetReturnSeriesUseCase(historical_use_case))


def _seed_prices(provider, symbol: str, prices: list[float]) -> None:
    provider.set_bars(symbol, [_bar(symbol, i + 1, p) for i, p in enumerate(prices)])


class TestEstimateFamaFrenchFromHistoricalData:
    async def test_unavailable_when_smb_hml_not_supplied(self, use_case, provider):
        _seed_prices(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109])
        _seed_prices(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8])

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert "SMB" in result.reason and "HML" in result.reason
        assert result.result is None

    async def test_never_fabricates_smb_hml_coefficients(self, use_case, provider):
        """Kalau SMB/HML tidak ada, TIDAK ADA beta_smb/beta_hml yang dikembalikan sama sekali."""
        _seed_prices(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109])
        _seed_prices(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8])

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.result is None

    async def test_available_when_smb_hml_supplied_and_aligned(self, use_case, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        market_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        _seed_prices(provider, "AAPL", asset_prices)
        _seed_prices(provider, "SPY", market_prices)
        # 10 harga -> 9 return -> smb/hml harus 9 elemen. Nilai BERVARIASI
        # (bukan konstan) -- kolom faktor konstan kolinear sempurna dengan
        # intercept (design matrix rank-deficient), ditolak FactorRegressionService.
        smb_returns = [0.001, 0.002, -0.001, 0.003, 0.0, -0.002, 0.001, -0.001, 0.002]
        hml_returns = [-0.001, 0.0, 0.002, -0.002, 0.001, 0.0, -0.001, 0.001, -0.002]

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                smb_returns=smb_returns,
                hml_returns=hml_returns,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.observations_used == 9

    async def test_unavailable_when_smb_hml_length_mismatch(self, use_case, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        market_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        _seed_prices(provider, "AAPL", asset_prices)
        _seed_prices(provider, "SPY", market_prices)

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                smb_returns=[0.001, 0.002],  # panjang tidak sesuai (harusnya 9)
                hml_returns=[0.001, 0.002],
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert "length" in result.reason.lower()

    async def test_unavailable_when_provider_fails(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                smb_returns=[0.001] * 9,
                hml_returns=[0.001] * 9,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_unavailable_when_insufficient_overlap(self, use_case, provider):
        _seed_prices(provider, "AAPL", [100])
        _seed_prices(provider, "SPY", [50])

        result = await use_case.execute(
            EstimateFamaFrenchFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                smb_returns=[0.001],
                hml_returns=[0.001],
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

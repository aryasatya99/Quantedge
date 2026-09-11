"""
Integration Tests: Massive -> HistoricalMarketDataProvider ->
GetReturnSeriesUseCase -> CAPM / Fama-French / Factor Model use cases

Membuktikan bahwa response Massive yang REAL SHAPE-nya (status/results
dengan t/o/h/l/c/v, sama seperti yang diverifikasi live) mengalir dengan
benar ke masing-masing model lewat HTTP yang di-mock (httpx.MockTransport)
-- deterministik untuk CI, TIDAK PERNAH memanggil API Massive sungguhan
(lihat backend/scripts/live_*_smoke_test.py untuk verifikasi live
terpisah).

Fama-French: use case TIDAK PERNAH meresolusi SMB/HML secara otomatis
(tidak ada integrasi Ken French Data Library) -- test di sini
membuktikan (a) asset/market excess returns tetap beres diresolusi dari
Massive, dan (b) tanpa smb_returns/hml_returns hasil SELALU UNAVAILABLE
dengan reason yang jelas, bukan angka yang dikarang.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from app.application.dto.factor_model_dto import AnalyzeFactorModelInput
from app.application.dto.fama_french_dto import EstimateFamaFrenchFromHistoricalDataInput
from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.dto.portfolio_theory_dto import AnalyzeCapmFromHistoricalDataInput
from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.factor_model import FactorId, FactorStatus
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

BASE_URL = "https://api.massive.com"


@pytest.fixture(autouse=True)
def _patch_httpx_client(monkeypatch):
    handler_holder: dict = {}
    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        if "transport" not in kwargs and handler_holder.get("handler") is not None:
            kwargs["transport"] = httpx.MockTransport(handler_holder["handler"])
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
    yield handler_holder


def _mock_aggs_response(symbol: str, num_bars: int, base_price: float, daily_delta: float) -> dict:
    start = date(2026, 1, 1)
    results = []
    price = base_price
    for i in range(num_bars):
        price += daily_delta if i % 3 != 0 else -daily_delta / 2
        day = start + timedelta(days=i)
        ts_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        results.append(
            {"t": ts_ms, "o": price - 0.2, "h": price + 0.3, "l": price - 0.3, "c": price, "v": 1_000_000}
        )
    return {
        "ticker": symbol,
        "queryCount": num_bars,
        "resultsCount": num_bars,
        "adjusted": True,
        "results": results,
        "status": "OK",
        "request_id": "test-request-id",
        "count": num_bars,
    }


def _make_return_series_use_case(handler) -> tuple[GetReturnSeriesUseCase, FakeHistoricalPriceRepository]:
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return GetReturnSeriesUseCase(historical_use_case), repository


def _multi_symbol_handler(prices_by_symbol: dict[str, dict]):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        for symbol, response_body in prices_by_symbol.items():
            if f"/v2/aggs/ticker/{symbol}/range/" in url:
                return httpx.Response(200, json=response_body)
        return httpx.Response(404, json={"status": "NOT_FOUND", "results": []})

    return handler


async def test_capm_resolves_real_shaped_massive_data(_patch_httpx_client):
    num_bars = 40
    prices_by_symbol = {
        "AAPL": _mock_aggs_response("AAPL", num_bars, base_price=200.0, daily_delta=1.2),
        "SPY": _mock_aggs_response("SPY", num_bars, base_price=500.0, daily_delta=0.8),
    }
    _patch_httpx_client["handler"] = _multi_symbol_handler(prices_by_symbol)

    return_series_use_case, _ = _make_return_series_use_case(_patch_httpx_client["handler"])
    capm_use_case = AnalyzeCapmFromHistoricalDataUseCase(return_series_use_case)

    result = await capm_use_case.execute(
        AnalyzeCapmFromHistoricalDataInput(
            asset_symbol="AAPL",
            market_symbol="SPY",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
            risk_free_rate=0.02,
        )
    )

    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.observations_used == num_bars - 1  # returns = N bars - 1
    assert isinstance(result.result.beta, float)
    assert isinstance(result.result.alpha, float)
    assert isinstance(result.result.expected_return, float)


async def test_fama_french_resolves_asset_market_but_stays_unavailable_without_smb_hml(
    _patch_httpx_client,
):
    num_bars = 30
    prices_by_symbol = {
        "AAPL": _mock_aggs_response("AAPL", num_bars, base_price=200.0, daily_delta=1.0),
        "SPY": _mock_aggs_response("SPY", num_bars, base_price=500.0, daily_delta=0.7),
    }
    _patch_httpx_client["handler"] = _multi_symbol_handler(prices_by_symbol)

    return_series_use_case, _ = _make_return_series_use_case(_patch_httpx_client["handler"])
    ff_use_case = EstimateFamaFrenchFromHistoricalDataUseCase(return_series_use_case)

    result = await ff_use_case.execute(
        EstimateFamaFrenchFromHistoricalDataInput(
            asset_symbol="AAPL",
            market_symbol="SPY",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
            risk_free_rate=0.02,
            smb_returns=None,
            hml_returns=None,
        )
    )

    # Never fabricated -- SMB/HML unavailable means the whole model is UNAVAILABLE,
    # even though real asset/market data from Massive would otherwise be sufficient.
    assert result.status == AnalysisAvailability.UNAVAILABLE
    assert result.result is None
    assert "SMB" in result.reason and "HML" in result.reason


async def test_fama_french_available_when_smb_hml_supplied_alongside_real_massive_data(
    _patch_httpx_client,
):
    num_bars = 10
    prices_by_symbol = {
        "AAPL": _mock_aggs_response("AAPL", num_bars, base_price=200.0, daily_delta=1.0),
        "SPY": _mock_aggs_response("SPY", num_bars, base_price=500.0, daily_delta=0.7),
    }
    _patch_httpx_client["handler"] = _multi_symbol_handler(prices_by_symbol)

    return_series_use_case, _ = _make_return_series_use_case(_patch_httpx_client["handler"])
    ff_use_case = EstimateFamaFrenchFromHistoricalDataUseCase(return_series_use_case)

    # 9 aligned observations expected (num_bars - 1 returns). Nilai
    # BERVARIASI (bukan konstan) -- kolom faktor konstan kolinear
    # sempurna dengan intercept (design matrix rank-deficient),
    # ditolak FactorRegressionService.
    caller_supplied_smb = [0.001, 0.002, -0.001, 0.003, 0.0, -0.002, 0.001, -0.001, 0.002][
        : num_bars - 1
    ]
    caller_supplied_hml = [-0.0005, 0.0, 0.001, -0.001, 0.0005, 0.0, -0.0005, 0.0005, -0.001][
        : num_bars - 1
    ]

    result = await ff_use_case.execute(
        EstimateFamaFrenchFromHistoricalDataInput(
            asset_symbol="AAPL",
            market_symbol="SPY",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
            risk_free_rate=0.02,
            smb_returns=caller_supplied_smb,
            hml_returns=caller_supplied_hml,
        )
    )

    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.observations_used == num_bars - 1
    assert isinstance(result.result.beta_market, float)


async def test_factor_model_resolves_market_exposure_from_real_shaped_massive_data(
    _patch_httpx_client,
):
    num_bars = 30
    prices_by_symbol = {
        "AAPL": _mock_aggs_response("AAPL", num_bars, base_price=200.0, daily_delta=1.5),
        "SPY": _mock_aggs_response("SPY", num_bars, base_price=500.0, daily_delta=0.6),
    }
    _patch_httpx_client["handler"] = _multi_symbol_handler(prices_by_symbol)

    return_series_use_case, _ = _make_return_series_use_case(_patch_httpx_client["handler"])
    factor_model_use_case = AnalyzeFactorModelUseCase(
        FakeHoldingRepository(), FakeMarketDataRepository(), return_series_use_case
    )

    result = await factor_model_use_case.execute(
        AnalyzeFactorModelInput(
            user_id=uuid.uuid4(),
            factor_ids=[FactorId.MARKET],
            asset_symbol="AAPL",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
            benchmark_symbols={FactorId.MARKET: "SPY"},
        )
    )

    market_factor = result.factors[0]
    assert market_factor.status == FactorStatus.AVAILABLE
    assert market_factor.exposure is not None
    assert market_factor.contribution is not None

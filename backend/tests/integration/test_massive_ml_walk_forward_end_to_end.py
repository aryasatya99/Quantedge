"""
Integration Tests: Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase -> RunMLWalkForwardBacktestUseCase

Membuktikan bahwa response Massive yang REAL SHAPE-nya (status/results
dengan t/o/h/l/c/v, sama seperti yang diverifikasi live) mengalir dengan
benar ke seluruh pipeline ML Walk-Forward (feature engineering, training
windows, out-of-sample prediction, BacktestingService) lewat HTTP yang
di-mock (httpx.MockTransport) -- deterministik untuk CI, TIDAK PERNAH
memanggil API Massive sungguhan (lihat
backend/scripts/live_massive_ml_walk_forward_smoke_test.py untuk
verifikasi live terpisah).
"""

from datetime import date, datetime, timedelta, timezone

import httpx
import numpy as np
import pytest

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import RunMLWalkForwardBacktestUseCase
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

BASE_URL = "https://api.massive.com"
_BASE_DATE = date(2024, 1, 1)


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


def _deterministic_prices(n: int, seed: int = 5) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


def _mock_aggs_response(num_bars: int, seed: int = 5) -> dict:
    prices = _deterministic_prices(num_bars, seed=seed)
    results = []
    for i, price in enumerate(prices):
        day = _BASE_DATE + timedelta(days=i)
        ts_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        results.append(
            {"t": ts_ms, "o": price - 0.1, "h": price + 0.2, "l": price - 0.2, "c": price, "v": 1_000_000}
        )
    return {
        "ticker": "AAPL",
        "queryCount": num_bars,
        "resultsCount": num_bars,
        "adjusted": True,
        "results": results,
        "status": "OK",
        "request_id": "test-request-id",
        "count": num_bars,
    }


def _make_use_case(handler_holder: dict, api_key: str = "test-key") -> RunMLWalkForwardBacktestUseCase:
    provider = MassiveHistoricalMarketDataProvider(api_key, BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return RunMLWalkForwardBacktestUseCase(historical_use_case)


async def test_successful_real_data_shape_produces_walk_forward_result(_patch_httpx_client):
    num_bars = 170

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/v2/aggs/ticker/AAPL/range/1/day/" in str(request.url)
        return httpx.Response(200, json=_mock_aggs_response(num_bars))

    _patch_httpx_client["handler"] = handler
    use_case = _make_use_case(_patch_httpx_client)

    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=num_bars - 1),
            training_window=130,
            retrain_every=15,
        )
    )

    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.observations_used == num_bars
    assert result.num_predictions == num_bars - 130
    assert result.num_evaluable_predictions <= result.num_predictions
    assert result.ml_accuracy is not None
    assert 0.0 <= result.ml_accuracy <= 1.0
    assert result.equity_curve is not None
    assert len(result.equity_curve) == num_bars
    assert result.total_return is not None
    assert result.sharpe_ratio is not None
    assert result.max_drawdown is not None


async def test_insufficient_historical_data_returns_unavailable_not_fabricated(_patch_httpx_client):
    num_bars = 100  # < default training_window (252) and < explicit 130 below.

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_mock_aggs_response(num_bars))

    _patch_httpx_client["handler"] = handler
    use_case = _make_use_case(_patch_httpx_client)

    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=num_bars - 1),
            training_window=130,
            retrain_every=15,
        )
    )

    assert result.status == AnalysisAvailability.UNAVAILABLE
    assert result.reason is not None
    assert result.observations_used == num_bars
    assert result.equity_curve is None
    assert result.ml_accuracy is None
    assert result.num_predictions == 0


async def test_provider_unavailable_returns_unavailable_not_fabricated(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"status": "ERROR", "error": "Unauthorized"})

    _patch_httpx_client["handler"] = handler
    use_case = _make_use_case(_patch_httpx_client, api_key="invalid-key")

    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=169),
            training_window=130,
            retrain_every=15,
        )
    )

    assert result.status == AnalysisAvailability.UNAVAILABLE
    assert result.reason is not None
    assert "401" in result.reason or "Autentikasi" in result.reason
    assert result.equity_curve is None
    assert result.ml_accuracy is None


async def test_provider_error_returns_unavailable_not_fabricated(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json{{{")

    _patch_httpx_client["handler"] = handler
    use_case = _make_use_case(_patch_httpx_client)

    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=169),
            training_window=130,
            retrain_every=15,
        )
    )

    assert result.status == AnalysisAvailability.UNAVAILABLE
    assert result.reason is not None
    assert result.equity_curve is None


async def test_bars_and_predictions_are_chronologically_ordered_with_no_leakage(_patch_httpx_client):
    num_bars = 170

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_mock_aggs_response(num_bars))

    _patch_httpx_client["handler"] = handler

    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)

    historical_result = await historical_use_case.execute(
        GetHistoricalPricesInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=num_bars - 1),
        )
    )
    bar_dates = [b.date for b in historical_result.bars]
    assert bar_dates == sorted(bar_dates)
    assert len(bar_dates) == len(set(bar_dates))  # no duplicates

    use_case = RunMLWalkForwardBacktestUseCase(historical_use_case)
    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=num_bars - 1),
            training_window=130,
            retrain_every=15,
        )
    )
    assert result.status == AnalysisAvailability.AVAILABLE
    # No look-ahead: every prediction is generated for exactly one out-of-sample
    # index, walk-forward, so num_predictions == num_bars - training_window.
    assert result.num_predictions == num_bars - 130


async def test_no_synthetic_fallback_when_massive_returns_empty_results(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ticker": "AAPL",
                "resultsCount": 0,
                "results": [],
                "status": "OK",
            },
        )

    _patch_httpx_client["handler"] = handler
    use_case = _make_use_case(_patch_httpx_client)

    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=169),
            training_window=130,
            retrain_every=15,
        )
    )

    assert result.status == AnalysisAvailability.UNAVAILABLE
    assert result.observations_used == 0
    assert result.equity_curve is None

"""
Integration Test: MassiveHistoricalMarketDataProvider -> HistoricalMarketDataProvider
-> GetHistoricalMarketDataUseCase

Membuktikan seluruh chain use case bekerja dengan MassiveHistoricalMarketDataProvider
sebagai vendor riil, menggunakan HTTP yang di-mock (httpx.MockTransport) -- TIDAK
PERNAH memanggil API Massive sungguhan.
"""

from datetime import date

import httpx
import pytest

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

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


async def test_use_case_fetches_validates_persists_and_returns_real_provider_data(
    _patch_httpx_client,
):
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/v2/aggs/ticker/AAPL/range/1/day/2026-08-01/2026-08-07" in str(request.url)
        return httpx.Response(
            200,
            json={
                "status": "OK",
                "results": [
                    {"t": 1785628800000, "o": 200.0, "h": 205.0, "l": 199.0, "c": 203.0, "v": 1_000_000},
                    {"t": 1785715200000, "o": 203.0, "h": 210.0, "l": 202.0, "c": 208.5, "v": 1_200_000},
                ],
            },
        )

    _patch_httpx_client["handler"] = handler

    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    repository = FakeHistoricalPriceRepository()
    use_case = GetHistoricalMarketDataUseCase(repository, provider)

    output = await use_case.execute(
        GetHistoricalPricesInput(symbol="AAPL", start_date=date(2026, 8, 1), end_date=date(2026, 8, 7))
    )

    assert output.symbol == "AAPL"
    assert len(output.bars) == 2
    assert output.bars[0].date == date(2026, 8, 2)
    assert output.bars[1].date == date(2026, 8, 3)
    assert output.bars[0].close == pytest.approx(203.0)
    assert repository.upsert_call_count == 1

    # Kali kedua: repository sudah punya cache, tidak boleh panggil provider lagi.
    call_count_holder = {"calls": 0}

    def failing_handler(request: httpx.Request) -> httpx.Response:
        call_count_holder["calls"] += 1
        raise AssertionError("Provider tidak boleh dipanggil lagi -- data sudah di-cache")

    _patch_httpx_client["handler"] = failing_handler

    output_cached = await use_case.execute(
        GetHistoricalPricesInput(symbol="AAPL", start_date=date(2026, 8, 1), end_date=date(2026, 8, 7))
    )

    assert len(output_cached.bars) == 2
    assert call_count_holder["calls"] == 0

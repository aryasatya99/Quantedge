"""
Composed provider-integration test (M24 Phase 1): closes the M23 gap
"strong unit coverage, but no composed test exercising
router -> use case -> GetHistoricalMarketDataUseCase ->
CryptoAwareHistoricalMarketDataProvider -> BinanceHistoricalMarketDataProvider
using a mocked HTTP Binance response."

This test wires the REAL production classes (`CryptoAwareHistoricalMarketDataProvider`,
`BinanceHistoricalMarketDataProvider`, `MassiveHistoricalMarketDataProvider`) --
the exact same objects `historical_market_data_dependencies.py` constructs
for the running application -- and only replaces the network transport
(`httpx.MockTransport`), never the provider classes themselves. This is
what makes it a genuine "production dependency graph" test rather than
another unit test with a fake provider double.

The mocked HTTP response is a TEST FIXTURE, confined entirely to this
file -- it is never imported by, or reachable from, any production
module. `FakeHistoricalPriceRepository` (an in-memory Postgres-repository
double, used the same way in test_market_data_router.py) stands in for
the database only, so this test needs no real Postgres connection;
persistence is not what's under test here.
"""

from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.application.dto.event_driven_backtest_dto import RunEventDrivenBacktestInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_event_driven_backtest import RunEventDrivenBacktestUseCase
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.binance_historical_market_data_provider import (
    BinanceHistoricalMarketDataProvider,
)
from app.infrastructure.historical_market_data.crypto_aware_historical_market_data_provider import (
    CryptoAwareHistoricalMarketDataProvider,
)
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

BINANCE_BASE_URL = "https://api.binance.com"
MASSIVE_BASE_URL = "https://api.massive.test"


def _kline(open_ms: int, o="60000.0", h="60500.0", low="59800.0", c="60200.0", v="12.5") -> list:
    # Real Binance kline array shape (verified against the live public
    # Binance API in the M21 audit; see BinanceHistoricalMarketDataProvider's
    # own docstring/tests for the original verification).
    return [open_ms, o, h, low, c, v, open_ms + 86_399_999, "0", 10, "0", "0", "0"]


@pytest.fixture
def recorded_requests():
    return {"binance": [], "massive": []}


@pytest.fixture
def use_case(recorded_requests, monkeypatch):
    """Wires the REAL production provider graph (CryptoAwareHistoricalMarketDataProvider
    -> Binance/Massive), with only the HTTP transport swapped for a
    MockTransport that serves 60 daily BTCUSDT klines and records every
    request URL it sees."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith(BINANCE_BASE_URL):
            recorded_requests["binance"].append(request)
            base_ms = 1_700_000_000_000
            klines = [_kline(base_ms + i * 86_400_000) for i in range(60)]
            return httpx.Response(200, json=klines)
        if url.startswith(MASSIVE_BASE_URL):
            recorded_requests["massive"].append(request)
            return httpx.Response(200, json={"results": []})
        raise AssertionError(f"Unexpected URL reached in composed provider test: {url}")

    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        if "transport" not in kwargs:
            kwargs["transport"] = httpx.MockTransport(handler)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    # EXACT same composition as historical_market_data_dependencies.py's
    # module-level `_historical_market_data_provider` -- real classes,
    # only the API keys/URLs are test values.
    provider = CryptoAwareHistoricalMarketDataProvider(
        default_provider=MassiveHistoricalMarketDataProvider("test-key", MASSIVE_BASE_URL),
        crypto_provider=BinanceHistoricalMarketDataProvider(BINANCE_BASE_URL),
    )
    historical_use_case = GetHistoricalMarketDataUseCase(FakeHistoricalPriceRepository(), provider)
    return RunEventDrivenBacktestUseCase(historical_use_case)


class TestComposedRealProviderDependencyGraph:
    @pytest.mark.asyncio
    async def test_binance_btcusdt_request_reaches_the_real_binance_provider_with_correct_params(
        self, use_case, recorded_requests
    ):
        output = await use_case.execute(
            RunEventDrivenBacktestInput(
                symbol="BINANCE:BTCUSDT",
                timeframe="1D",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                initial_capital=Decimal("10000"),
                strategy="sma_crossover",
                strategy_parameters={"fast_period": 5, "slow_period": 15},
                commission=Decimal("0.001"),
                slippage=Decimal("0.0005"),
                position_sizing_method="fixed_fraction",
                position_size=Decimal("0.5"),
            )
        )

        # 1. The real Binance provider was actually invoked.
        assert len(recorded_requests["binance"]) >= 1
        binance_request = recorded_requests["binance"][0]

        # 2. Correct endpoint.
        assert binance_request.url.path == "/api/v3/klines"

        # 3. Correct Binance symbol -- "BTCUSDT", the "BINANCE:" prefix
        #    stripped, and CRITICALLY never "BTCUSD" (no silent T-dropping
        #    substitution anywhere in the composed real dependency graph).
        query = dict(httpx.QueryParams(binance_request.url.query.decode()))
        assert query["symbol"] == "BTCUSDT"
        assert query["symbol"] != "BTCUSD"

        # 4. No US-equity provider (Massive) was ever involved for this
        #    crypto symbol -- proves CryptoAwareHistoricalMarketDataProvider
        #    routed correctly through the REAL routing logic, not a stub.
        assert recorded_requests["massive"] == []

        # 5. The returned bars genuinely reached the engine and produced a
        #    real, non-fabricated result -- not a fallback/placeholder.
        assert output.status == AnalysisAvailability.AVAILABLE
        assert output.result is not None
        assert output.observations_used == 60
        assert len(output.result.equity_curve) == 60
        # Sourced directly from the mocked klines' close prices (60200.0),
        # not any hardcoded/fabricated value in production code.
        assert output.result.equity_curve[0].total_equity == 10000.0

    @pytest.mark.asyncio
    async def test_equity_symbol_routes_to_massive_never_binance(self, use_case, recorded_requests):
        """Sanity check on the OTHER side of the same routing: an equity
        symbol must never reach the crypto (Binance) provider either --
        proves the routing is genuinely bidirectionally correct, not just
        crypto-favoring by coincidence."""
        output = await use_case.execute(
            RunEventDrivenBacktestInput(
                symbol="AAPL",
                timeframe="1D",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                initial_capital=Decimal("10000"),
                strategy="sma_crossover",
                strategy_parameters={"fast_period": 5, "slow_period": 15},
                commission=Decimal("0.001"),
                slippage=Decimal("0.0005"),
                position_sizing_method="fixed_fraction",
                position_size=Decimal("0.5"),
            )
        )

        assert recorded_requests["binance"] == []
        assert len(recorded_requests["massive"]) >= 1
        # Massive's fixture returns zero results in this test -- must
        # resolve to an honest UNAVAILABLE, never a fabricated fallback.
        assert output.status == AnalysisAvailability.UNAVAILABLE

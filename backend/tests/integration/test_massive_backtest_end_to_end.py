"""
Integration Test: Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase -> BacktestStrategyFromHistoricalDataUseCase
-> BacktestingService -> BacktestResult

Membuktikan seluruh chain bekerja dengan MassiveHistoricalMarketDataProvider
sebagai vendor riil, memakai HTTP yang di-mock (httpx.MockTransport) untuk CI
deterministik -- TIDAK PERNAH memanggil API Massive sungguhan di sini (lihat
scripts/live_massive_backtest_smoke_test.py untuk verifikasi live terpisah).
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from app.application.dto.backtest_dto import RunBacktestOutput
from app.application.dto.strategy_dto import BacktestStrategyFromHistoricalDataInput, SaveStrategyInput
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    IndicatorType,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_strategy_repository import FakeStrategyRepository

BASE_URL = "https://api.massive.com"
USER_ID = uuid.uuid4()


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


def _sma_cross_group(short: int, long: int) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=short),
                operator=ComparisonOperator.GREATER_THAN,
                right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=long),
            )
        ],
    )


def _mock_aggs_response(num_bars: int) -> dict:
    """
    Bentuk response Massive persis seperti yang diverifikasi manual/live
    (status/ticker/resultsCount/adjusted/results[]/count) -- harga dibuat
    berosilasi (bukan monoton) supaya strategi SMA crossover sederhana
    menghasilkan >=1 trade, meniru pergerakan pasar riil, bukan data acak.
    """
    start = date(2026, 1, 1)
    results = []
    price = 100.0
    for i in range(num_bars):
        # Trend naik 60 hari pertama, lalu trend turun -- memicu SMA(5) x SMA(20) crossover.
        price += 0.8 if i < 60 else -0.6
        day = start + timedelta(days=i)
        ts_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        results.append(
            {
                "t": ts_ms,
                "o": price - 0.3,
                "h": price + 0.5,
                "l": price - 0.5,
                "c": price,
                "v": 1_000_000 + i * 100,
            }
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


async def test_full_chain_massive_to_backtest_result(_patch_httpx_client):
    num_bars = 90

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/v2/aggs/ticker/AAPL/range/1/day/" in str(request.url)
        return httpx.Response(200, json=_mock_aggs_response(num_bars))

    _patch_httpx_client["handler"] = handler

    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

    strategy_repository = FakeStrategyRepository()
    strategy = await CreateStrategyUseCase(strategy_repository).execute(
        SaveStrategyInput(
            user_id=USER_ID,
            name="Golden Cross",
            description="",
            symbol="AAPL",
            timeframe=None,
            entry_rule=_sma_cross_group(5, 20),
            exit_rule=_sma_cross_group(20, 5),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )

    use_case = BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)

    result = await use_case.execute(
        BacktestStrategyFromHistoricalDataInput(
            strategy_id=strategy.id,
            user_id=USER_ID,
            symbol="AAPL",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
        )
    )

    # 1 & 2: real (mocked-HTTP) Massive bars reached the use case & engine.
    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.observations_used == num_bars
    assert historical_repository.upsert_call_count == 1

    assert isinstance(result.result, RunBacktestOutput)
    output = result.result

    # 3 & 4: strategy executed against those prices, trades occurred.
    assert output.num_trades > 0

    # 5: equity curve generated, one point per bar (no data dropped).
    assert len(output.equity_curve) == num_bars

    # 6, 7, 8: standard metrics computed via the untouched BacktestingService.
    assert isinstance(output.total_return, float)
    assert isinstance(output.max_drawdown, float)
    assert output.max_drawdown >= 0
    assert isinstance(output.sharpe_ratio, float)

    # 9: non-zero trade count already asserted above.

    # 10, 11, 12: no synthetic fallback / interpolation / silent discard --
    # every mocked bar we generated is reflected 1:1 in the equity curve.
    assert result.reason is None


async def test_benchmark_comparison_resolves_through_same_massive_and_coalescing_infra(
    _patch_httpx_client,
):
    """
    Proves the new optional benchmark_symbol on
    BacktestStrategyFromHistoricalDataUseCase does NOT bypass the
    historical-data provider/coalescing layer -- both the asset (AAPL)
    and benchmark (SPY) fetches go through the SAME
    MassiveHistoricalMarketDataProvider + GetHistoricalMarketDataUseCase
    instance (and therefore the same request-coalescing registry, see
    get_historical_market_data.py) used everywhere else in the app.
    """
    num_bars = 90
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(200, json=_mock_aggs_response(num_bars))

    _patch_httpx_client["handler"] = handler

    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

    strategy_repository = FakeStrategyRepository()
    strategy = await CreateStrategyUseCase(strategy_repository).execute(
        SaveStrategyInput(
            user_id=USER_ID,
            name="Golden Cross with Benchmark",
            description="",
            symbol="AAPL",
            timeframe=None,
            entry_rule=_sma_cross_group(5, 20),
            exit_rule=_sma_cross_group(20, 5),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )

    use_case = BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)

    result = await use_case.execute(
        BacktestStrategyFromHistoricalDataInput(
            strategy_id=strategy.id,
            user_id=USER_ID,
            symbol="AAPL",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=num_bars - 1),
            benchmark_symbol="SPY",
        )
    )

    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.result.benchmark_return is not None
    assert result.result.alpha is not None
    assert result.result.beta is not None

    # Exactly 2 real (mocked) upstream calls: one for AAPL, one for SPY --
    # each hitting the real Massive URL shape, proving no bypass/fabrication.
    assert len(requested_urls) == 2
    assert any("/v2/aggs/ticker/AAPL/range/1/day/" in url for url in requested_urls)
    assert any("/v2/aggs/ticker/SPY/range/1/day/" in url for url in requested_urls)

    # Both symbols were persisted via the same cache-aside repository --
    # proves the coalescing/cache-aside path (get_historical_market_data.py)
    # handled both fetches, not a separate ad-hoc code path.
    assert historical_repository.upsert_call_count == 2

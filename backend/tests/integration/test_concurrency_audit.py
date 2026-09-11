"""
Integration Tests: Concurrency & Load-Safety Audit

Deterministic (non-timing-based where possible) tests proving QuantEdge
stays correct when multiple expensive ML/backtesting requests execute
concurrently, now that XGBoost training runs via asyncio.to_thread
(see ml_walk_forward_service.py / train_ml_model.py). All price data is
synthetic/deterministic -- TIDAK PERNAH memanggil Massive sungguhan
(concurrency correctness is independent of which vendor is wired up).
"""

import asyncio
import threading
from datetime import date, timedelta
from decimal import Decimal

import httpx
import numpy as np
import pytest

from app.application.dto.backtest_dto import RunBacktestInput
from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.ml_signal_dto import TrainMLModelInput
from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.use_cases import train_ml_model as train_ml_model_module
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_BASE_DATE = date(2024, 1, 1)


def _deterministic_prices(n: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


def _bar(symbol: str, day_offset: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=_BASE_DATE + timedelta(days=day_offset),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


class TestConcurrentMlTraining:
    """Phase 2: multiple /ml/train-style executions running concurrently."""

    async def test_two_concurrent_trainings_different_symbols_do_not_cross_contaminate(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)

        aapl_prices = _deterministic_prices(250, seed=1)
        googl_prices = _deterministic_prices(250, seed=2)

        result_aapl, result_googl = await asyncio.gather(
            use_case.execute(TrainMLModelInput(symbol="AAPL", prices=aapl_prices)),
            use_case.execute(TrainMLModelInput(symbol="GOOGL", prices=googl_prices)),
        )

        assert result_aapl.symbol == "AAPL"
        assert result_googl.symbol == "GOOGL"

        stored_aapl = await repository.get_latest("AAPL", result_aapl.model_name)
        stored_googl = await repository.get_latest("GOOGL", result_googl.model_name)
        assert stored_aapl is not None
        assert stored_googl is not None
        assert stored_aapl.symbol == "AAPL"
        assert stored_googl.symbol == "GOOGL"
        # Model B must never be retrievable under symbol A's key.
        assert stored_aapl.fitted_model is not stored_googl.fitted_model

    async def test_three_concurrent_trainings_all_complete_with_correct_isolated_results(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)
        symbols = ["AAPL", "GOOGL", "MSFT"]
        price_sets = {sym: _deterministic_prices(250, seed=i + 10) for i, sym in enumerate(symbols)}

        results = await asyncio.gather(
            *[
                use_case.execute(TrainMLModelInput(symbol=sym, prices=price_sets[sym]))
                for sym in symbols
            ]
        )

        assert {r.symbol for r in results} == set(symbols)
        for sym in symbols:
            stored = await repository.get_latest(sym, "xgboost_signal_v1")
            assert stored is not None
            assert stored.symbol == sym

        # Sequential re-run on fresh state must reproduce identical metrics
        # (random_state=42, deterministic input) -- proves concurrent
        # execution did not perturb any individual training's output.
        sequential_repository = InMemoryMLModelRepository()
        sequential_use_case = TrainMLModelUseCase(sequential_repository)
        for sym in symbols:
            sequential_result = await sequential_use_case.execute(
                TrainMLModelInput(symbol=sym, prices=price_sets[sym])
            )
            concurrent_result = next(r for r in results if r.symbol == sym)
            assert sequential_result.accuracy == pytest.approx(concurrent_result.accuracy)
            assert sequential_result.f1_score == pytest.approx(concurrent_result.f1_score)

    async def test_concurrent_training_of_same_symbol_leaves_repository_in_a_consistent_state(self):
        """
        Two concurrent trainings for the SAME (symbol, model_name) is a
        legitimate race (e.g. two browser tabs) -- last-write-wins is
        acceptable, but the repository must never end up with a
        corrupted/partial record (InMemoryMLModelRepository.save is
        guarded by an asyncio.Lock around the whole dict write).
        """
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)
        prices_a = _deterministic_prices(250, seed=5)
        prices_b = _deterministic_prices(250, seed=6)

        result_a, result_b = await asyncio.gather(
            use_case.execute(TrainMLModelInput(symbol="AAPL", prices=prices_a, model_version="a")),
            use_case.execute(TrainMLModelInput(symbol="AAPL", prices=prices_b, model_version="b")),
        )

        stored = await repository.get_latest("AAPL", "xgboost_signal_v1")
        assert stored is not None
        assert stored.model_version in ("a", "b")
        # The stored record's fields are internally consistent (came from
        # exactly one of the two trainings, not an interleaved mix).
        expected = result_a if stored.model_version == "a" else result_b
        assert stored.accuracy == pytest.approx(expected.accuracy)


class TestConcurrentMlWalkForward:
    """Phase 2: multiple ML Walk-Forward requests running concurrently."""

    async def test_two_concurrent_walk_forward_runs_remain_isolated_and_correct(self):
        provider = FakeHistoricalMarketDataProvider()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(_deterministic_prices(170, seed=3))])
        provider.set_bars("GOOGL", [_bar("GOOGL", i, p) for i, p in enumerate(_deterministic_prices(170, seed=4))])
        historical_repository = FakeHistoricalPriceRepository()
        historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
        use_case = RunMLWalkForwardBacktestUseCase(historical_use_case)

        input_common = dict(
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=169),
            training_window=130,
            retrain_every=15,
        )

        result_aapl, result_googl = await asyncio.gather(
            use_case.execute(RunMLWalkForwardBacktestInput(symbol="AAPL", **input_common)),
            use_case.execute(RunMLWalkForwardBacktestInput(symbol="GOOGL", **input_common)),
        )

        assert result_aapl.status == AnalysisAvailability.AVAILABLE
        assert result_googl.status == AnalysisAvailability.AVAILABLE
        assert result_aapl.symbol == "AAPL"
        assert result_googl.symbol == "GOOGL"
        assert result_aapl.num_predictions == result_googl.num_predictions == 170 - 130
        # Different underlying price series (different seeds) -- equity
        # curves must not be identical (would indicate cross-contamination).
        assert result_aapl.equity_curve != result_googl.equity_curve


class TestEventLoopResponsivenessDuringTraining:
    """
    Phase 3: proves the event loop stays free while a training call is
    in-flight on its worker thread -- deterministic synchronization via
    threading.Event, NO arbitrary sleep/timing thresholds.
    """

    async def test_lightweight_coroutine_progresses_while_training_thread_is_held(self, monkeypatch):
        worker_entered = threading.Event()
        release_worker = threading.Event()
        heartbeat_count = 0

        def blocked_train_and_evaluate(*args, **kwargs):
            # Signals it has actually started running (proving it's off
            # the event loop -- the event loop thread would deadlock here
            # if this ran inline, since nothing else could set release_worker).
            worker_entered.set()
            release_worker.wait(timeout=5)
            return real_train_and_evaluate(*args, **kwargs)

        real_train_and_evaluate = MLModelTrainingService.train_and_evaluate
        monkeypatch.setattr(
            train_ml_model_module.MLModelTrainingService,
            "train_and_evaluate",
            staticmethod(blocked_train_and_evaluate),
        )

        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)
        prices = _deterministic_prices(250, seed=8)

        async def heartbeat_loop():
            nonlocal heartbeat_count
            # Waits (via the worker thread flag, not a fixed sleep) until
            # training has actually entered its blocked section, then
            # proves the event loop can still schedule other coroutines
            # by ticking a counter a few times before releasing the worker.
            while not worker_entered.is_set():
                await asyncio.sleep(0)
            for _ in range(5):
                heartbeat_count += 1
                await asyncio.sleep(0)
            release_worker.set()

        training_task = asyncio.create_task(
            use_case.execute(TrainMLModelInput(symbol="AAPL", prices=prices))
        )
        heartbeat_task = asyncio.create_task(heartbeat_loop())

        result, _ = await asyncio.gather(training_task, heartbeat_task)

        assert worker_entered.is_set()
        assert heartbeat_count == 5
        assert result.symbol == "AAPL"


class TestModelRepositoryConcurrencySafety:
    """
    Phase 5: complete read/write sequence analysis for InMemoryMLModelRepository
    under concurrency -- Python dict thread-safety alone is not sufficient
    proof; this exercises save/get_latest/find_all together concurrently.
    """

    async def test_concurrent_saves_to_different_symbols_never_collide(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)
        symbols = [f"SYM{i}" for i in range(5)]

        await asyncio.gather(
            *[
                use_case.execute(
                    TrainMLModelInput(symbol=sym, prices=_deterministic_prices(250, seed=i))
                )
                for i, sym in enumerate(symbols)
            ]
        )

        all_records = await repository.find_all()
        assert len(all_records) == len(symbols)
        assert {r.symbol for r in all_records} == set(symbols)

    async def test_concurrent_reads_during_a_write_never_see_a_partially_written_record(self):
        """
        get_latest() for a DIFFERENT key running concurrently with save()
        must never observe a torn/partial write -- InMemoryMLModelRepository
        serializes ALL access (save/get_latest/find_all) through one
        asyncio.Lock guarding the whole dict, so every read sees either
        the record BEFORE or AFTER a save, never a half-written state.
        """
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)

        await use_case.execute(TrainMLModelInput(symbol="EXISTING", prices=_deterministic_prices(250, seed=1)))

        async def read_existing_repeatedly():
            for _ in range(20):
                record = await repository.get_latest("EXISTING", "xgboost_signal_v1")
                assert record is not None
                assert record.symbol == "EXISTING"
                await asyncio.sleep(0)

        await asyncio.gather(
            use_case.execute(TrainMLModelInput(symbol="NEW", prices=_deterministic_prices(250, seed=2))),
            read_existing_repeatedly(),
        )


class TestMassiveRequestAmplification:
    """
    Phase 7 finding from the concurrency audit -- FIXED by the
    request-coalescing added to GetHistoricalMarketDataUseCase
    (`_fetch_coalesced`/`_fetch_and_persist`, see get_historical_market_data.py).
    This test originally documented the thundering-herd bug (5 concurrent
    cache-miss requests -> 5 upstream calls); it now asserts the fixed
    behavior (5 concurrent cache-miss requests -> exactly 1 upstream call,
    every caller still receives correct data).

    Uses the REAL MassiveHistoricalMarketDataProvider with a mocked HTTP
    transport (httpx.MockTransport) -- NOT the simplistic
    FakeHistoricalMarketDataProvider -- because genuine interleaving
    between concurrent coroutines requires a real async I/O boundary
    (httpx's async request pipeline has actual suspension points);
    the in-memory fakes have none, so asyncio.gather over them runs each
    coroutine to completion without ever interleaving, which would hide
    this race entirely. NO real Massive API call is made.
    """

    async def test_concurrent_identical_requests_on_cache_miss_each_call_the_provider(
        self, monkeypatch
    ):
        call_count = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            # Forces genuine interleaving between the concurrently-gathered
            # coroutines (a real Massive HTTP round-trip would naturally
            # suspend here too) -- deterministic yield, not a timing guess.
            await asyncio.sleep(0.01)
            results = [
                {"t": 1704067200000 + i * 86400000, "o": 100 + i, "h": 101 + i, "l": 99 + i, "c": 100 + i, "v": 1000}
                for i in range(100)
            ]
            return httpx.Response(200, json={"status": "OK", "results": results})

        original_init = httpx.AsyncClient.__init__

        def patched_init(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            original_init(self, *args, **kwargs)

        monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

        provider = MassiveHistoricalMarketDataProvider("test-key", "https://api.massive.com")
        historical_repository = FakeHistoricalPriceRepository()
        use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

        request = GetHistoricalPricesInput(
            symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=99)
        )

        results = await asyncio.gather(*[use_case.execute(request) for _ in range(5)])

        assert all(len(r.bars) == 100 for r in results)
        # All 5 concurrent callers must receive byte-identical data.
        first_bars = [b.__dict__ for b in results[0].bars]
        for other in results[1:]:
            assert [b.__dict__ for b in other.bars] == first_bars
        # Coalesced: 5 concurrent cache-miss requests for the identical key
        # -> exactly 1 upstream HTTP call (was 5 before the fix).
        assert call_count == 1

    async def test_cache_hit_path_does_not_amplify(self):
        """Once bars are persisted, concurrent requests reuse the cache -- no amplification here."""
        provider = FakeHistoricalMarketDataProvider()
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(100)])
        historical_repository = FakeHistoricalPriceRepository()
        use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

        request = GetHistoricalPricesInput(
            symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=99)
        )

        await use_case.execute(request)  # warms the cache
        assert provider.call_count == 1

        await asyncio.gather(*[use_case.execute(request) for _ in range(5)])

        # Cache already warm -- no further provider calls.
        assert provider.call_count == 1


class TestBacktestConcurrency:
    """Phase 8: concurrent raw-array backtests remain isolated (no shared mutable state)."""

    async def test_concurrent_backtests_with_different_inputs_remain_independent(self):
        use_case = RunBacktestUseCase()
        prices_a = _deterministic_prices(150, seed=20)
        prices_b = _deterministic_prices(150, seed=21)

        async def run(prices):
            return await asyncio.to_thread(
                use_case.execute,
                RunBacktestInput(
                    prices=prices,
                    short_window=5,
                    long_window=20,
                    initial_capital=10_000.0,
                    transaction_cost_pct=0.0,
                ),
            )

        result_a, result_b = await asyncio.gather(run(prices_a), run(prices_b))

        assert result_a.equity_curve != result_b.equity_curve

        # Same input run again sequentially must reproduce result_a exactly
        # (BacktestingService is a pure function of its inputs -- no shared
        # mutable equity-curve/portfolio state across calls).
        result_a_repeat = use_case.execute(
            RunBacktestInput(
                prices=prices_a,
                short_window=5,
                long_window=20,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )
        assert result_a_repeat.equity_curve == result_a.equity_curve
        assert result_a_repeat.total_return == pytest.approx(result_a.total_return)

    async def test_same_input_produces_identical_result_when_run_concurrently_many_times(self):
        use_case = RunBacktestUseCase()
        prices = _deterministic_prices(150, seed=22)
        request = RunBacktestInput(
            prices=prices,
            short_window=5,
            long_window=20,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0,
        )

        results = await asyncio.gather(
            *[asyncio.to_thread(use_case.execute, request) for _ in range(4)]
        )

        first = results[0]
        for other in results[1:]:
            assert other.equity_curve == first.equity_curve
            assert other.total_return == pytest.approx(first.total_return)

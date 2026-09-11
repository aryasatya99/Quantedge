"""
Performance regression: the engine must stay roughly O(N), not O(N^2).

Historical bug: StrategyContext used to be built with `candles[:i+1]`
every iteration, which copies a growing list each call and makes a
full run O(N^2) -- invisible on small fixtures, catastrophic at 100k+
candles (10s+ instead of <1s). CandleWindow (a zero-copy view) fixed
this; this test locks the complexity in by asserting run time scales
sub-quadratically as N grows 10x.
"""

import math
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.services.event_driven_backtesting.engine import EngineConfig, EventDrivenBacktestEngine
from app.domain.services.event_driven_backtesting.ema_crossover_strategy import EMACrossoverStrategy
from app.domain.services.event_driven_backtesting.position_sizing import PositionSizingMethod

BASE = datetime(2020, 1, 1, tzinfo=timezone.utc)


def _candles(n: int) -> list[HistoricalPriceBar]:
    candles = []
    for i in range(n):
        p = 100 + 30 * math.sin(i / 50) + i * 0.001
        o = Decimal(str(round(p, 6)))
        candles.append(
            HistoricalPriceBar(
                symbol="TEST",
                date=(BASE + timedelta(minutes=i)).date(),
                interval=PriceInterval.ONE_MINUTE,
                open=o,
                high=o * Decimal("1.001"),
                low=o * Decimal("0.999"),
                close=o,
                adjusted_close=None,
                volume=100,
                timestamp=BASE + timedelta(minutes=i),
            )
        )
    return candles


def _run_and_time(n: int) -> float:
    strategy = EMACrossoverStrategy(fast_period=12, slow_period=26)
    engine = EventDrivenBacktestEngine(
        strategy,
        EngineConfig(
            initial_capital=Decimal("10000"),
            commission_rate=Decimal("0.001"),
            slippage_rate=Decimal("0.0005"),
            position_sizing_method=PositionSizingMethod.FIXED_FRACTION,
            position_size=Decimal("0.5"),
        ),
    )
    candles = _candles(n)
    start = time.perf_counter()
    engine.run(candles)
    return time.perf_counter() - start


def test_10x_candles_takes_nowhere_near_100x_the_time_not_quadratic():
    # Warm up interpreter/JIT-ish caches once so the first measurement
    # isn't dominated by import/allocation overhead.
    _run_and_time(2000)

    small_time = max(_run_and_time(5000), 1e-6)
    large_time = _run_and_time(50000)

    ratio = large_time / small_time
    # True O(N^2) would give ~100x; O(N) gives ~10x. Allow generous
    # headroom (up to 40x) for system noise/GC/decimal overhead while
    # still failing hard if quadratic behavior regresses.
    assert ratio < 40, (
        f"10x candles took {ratio:.1f}x longer ({small_time:.3f}s -> {large_time:.3f}s) "
        "-- looks quadratic, not linear"
    )


def test_100k_candles_completes_in_a_few_seconds():
    elapsed = _run_and_time(100_000)
    assert elapsed < 5.0, f"100k candles took {elapsed:.2f}s, expected well under 5s"

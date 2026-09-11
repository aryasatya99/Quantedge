from app.domain.entities.event_driven_position import Position
from app.domain.services.event_driven_backtesting.ema_crossover_strategy import EMACrossoverStrategy
from app.domain.services.event_driven_backtesting.rsi_mean_reversion_strategy import (
    RSIMeanReversionStrategy,
)
from app.domain.services.event_driven_backtesting.sma_crossover_strategy import SMACrossoverStrategy
from app.domain.services.event_driven_backtesting.strategy import SignalAction, StrategyContext

from .conftest import make_candles


def _signals_for(strategy, closes: list[float]) -> list[SignalAction]:
    candles = make_candles(closes)
    position = Position(symbol="TEST")
    actions = []
    for i in range(len(candles)):
        context = StrategyContext(candles=candles[: i + 1], position=position)
        actions.append(strategy.on_candle(context).action)
    return actions


def test_sma_crossover_buys_on_golden_cross_and_sells_on_death_cross():
    # Falling then rising then falling again forces the fast SMA to
    # cross above then below the slow SMA.
    closes = [100 - i for i in range(15)] + [85 + i * 3 for i in range(15)] + [130 - i * 3 for i in range(15)]
    actions = _signals_for(SMACrossoverStrategy(fast_period=3, slow_period=8), closes)
    assert SignalAction.BUY in actions
    assert SignalAction.SELL in actions
    assert actions.index(SignalAction.BUY) < actions.index(SignalAction.SELL)


def test_sma_crossover_holds_during_warmup():
    closes = [100.0] * 5
    actions = _signals_for(SMACrossoverStrategy(fast_period=3, slow_period=8), closes)
    assert all(a is SignalAction.HOLD for a in actions)


def test_sma_crossover_rejects_invalid_periods():
    import pytest

    with pytest.raises(ValueError):
        SMACrossoverStrategy(fast_period=10, slow_period=5)
    with pytest.raises(ValueError):
        SMACrossoverStrategy(fast_period=0, slow_period=5)


def test_ema_crossover_buys_on_golden_cross_and_sells_on_death_cross():
    closes = [100 - i for i in range(15)] + [85 + i * 3 for i in range(15)] + [130 - i * 3 for i in range(15)]
    actions = _signals_for(EMACrossoverStrategy(fast_period=3, slow_period=8), closes)
    assert SignalAction.BUY in actions
    assert SignalAction.SELL in actions


def test_ema_crossover_rejects_invalid_periods():
    import pytest

    with pytest.raises(ValueError):
        EMACrossoverStrategy(fast_period=10, slow_period=10)


def test_rsi_mean_reversion_buys_when_oversold_sells_when_overbought():
    # sharp decline drives RSI toward 0 (oversold), sharp rally drives it toward 100 (overbought).
    closes = [100 - i * 2 for i in range(20)] + [60 + i * 3 for i in range(20)]
    actions = _signals_for(
        RSIMeanReversionStrategy(rsi_period=14, oversold=30, overbought=70), closes
    )
    assert SignalAction.BUY in actions
    assert SignalAction.SELL in actions


def test_rsi_mean_reversion_holds_on_flat_prices():
    closes = [100.0] * 20
    actions = _signals_for(
        RSIMeanReversionStrategy(rsi_period=14, oversold=30, overbought=70), closes
    )
    assert all(a is SignalAction.HOLD for a in actions)


def test_rsi_rejects_invalid_thresholds():
    import pytest

    with pytest.raises(ValueError):
        RSIMeanReversionStrategy(rsi_period=14, oversold=70, overbought=30)
    with pytest.raises(ValueError):
        RSIMeanReversionStrategy(rsi_period=0, oversold=30, overbought=70)

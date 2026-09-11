"""
Unit Tests: MLSignalStrategyAdapter

Verifikasi integrasi: MLSignal -> Strategy Adapter -> BacktestingService
yang SUDAH ADA, TANPA memodifikasi engine backtesting sama sekali.
"""

from datetime import datetime, timezone

import pandas as pd

from app.domain.entities.ml_signal import MLSignal, MLSignalType
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.strategies.ml_signal_strategy_adapter import MLSignalStrategyAdapter


def _signal(signal_type: MLSignalType) -> MLSignal:
    return MLSignal(
        symbol="AAPL",
        signal=signal_type,
        probability=0.7,
        model_name="xgboost_signal_v1",
        model_version="1.0",
        generated_at=datetime.now(timezone.utc),
    )


class TestGenerateSignals:
    def test_buy_signal_holds_long_position_for_entire_range(self):
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.BUY))
        prices = pd.Series([100.0, 101.0, 102.0, 103.0])

        positions = adapter.generate_signals(prices)

        assert list(positions) == [1, 1, 1, 1]

    def test_hold_signal_stays_flat(self):
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.HOLD))
        prices = pd.Series([100.0, 101.0, 102.0])

        positions = adapter.generate_signals(prices)

        assert list(positions) == [0, 0, 0]

    def test_sell_signal_stays_flat_no_shorting(self):
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.SELL))
        prices = pd.Series([100.0, 99.0, 98.0])

        positions = adapter.generate_signals(prices)

        assert list(positions) == [0, 0, 0]

    def test_output_length_matches_input_prices(self):
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.BUY))
        prices = pd.Series(range(37), dtype=float)

        positions = adapter.generate_signals(prices)

        assert len(positions) == len(prices)


class TestBacktestingServiceIntegrationWithoutModification:
    def test_buy_signal_runs_through_existing_backtesting_service_unmodified(self):
        """
        Passes MLSignalStrategyAdapter directly into BacktestingService.run()
        -- the SAME engine entry point used by MovingAverageCrossoverStrategy
        and DynamicStrategy -- proving the ML Signal Engine integrates without
        touching BacktestingService's financial calculations.
        """
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.BUY))
        prices = pd.Series([100.0 + i for i in range(30)])

        result = BacktestingService.run(
            prices=prices,
            strategy=adapter,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0,
        )

        assert result.num_trades >= 1
        assert len(result.equity_curve) == len(prices)

    def test_hold_signal_produces_no_trades(self):
        adapter = MLSignalStrategyAdapter(_signal(MLSignalType.HOLD))
        prices = pd.Series([100.0 + i for i in range(30)])

        result = BacktestingService.run(
            prices=prices,
            strategy=adapter,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0,
        )

        assert result.num_trades == 0
        assert result.total_return == 0.0

"""
Unit Tests: MLWalkForwardStrategyAdapter

Verifikasi integrasi: MLWalkForwardResult.position_series -> Strategy
Adapter -> BacktestingService yang SUDAH ADA, TANPA memodifikasi
engine backtesting, dan TANPA menghitung P&L di kode ML.
"""

import numpy as np
import pandas as pd
import pytest

from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.strategies.ml_walk_forward_strategy_adapter import (
    MLWalkForwardStrategyAdapter,
)


def _prices(n=30) -> pd.Series:
    return pd.Series([100.0 + i for i in range(n)])


class TestGenerateSignals:
    def test_passes_through_position_series_unchanged(self):
        prices = _prices(10)
        positions = pd.Series([0, 0, 1, 1, 1, 0, 0, 1, 1, 0], dtype=int)
        adapter = MLWalkForwardStrategyAdapter(positions)

        result = adapter.generate_signals(prices)

        assert list(result) == list(positions)

    def test_rejects_mismatched_length(self):
        prices = _prices(10)
        positions = pd.Series([0, 1, 1], dtype=int)
        adapter = MLWalkForwardStrategyAdapter(positions)

        with pytest.raises(ValueError):
            adapter.generate_signals(prices)


class TestBacktestingServiceIntegrationWithoutModification:
    def test_time_varying_positions_run_through_existing_backtesting_service(self):
        """
        Feeds a time-varying (walk-forward-shaped) position series into
        BacktestingService.run() -- the SAME engine used by every other
        strategy in this codebase -- proving no duplicate P&L logic exists
        in the ML walk-forward code.
        """
        prices = _prices(30)
        positions = pd.Series([0] * 10 + [1] * 10 + [0] * 10, dtype=int)
        adapter = MLWalkForwardStrategyAdapter(positions)

        result = BacktestingService.run(
            prices=prices,
            strategy=adapter,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0,
        )

        assert len(result.equity_curve) == len(prices)
        assert result.num_trades >= 1

    def test_all_flat_positions_produce_no_trades_and_zero_return(self):
        prices = _prices(20)
        positions = pd.Series([0] * 20, dtype=int)
        adapter = MLWalkForwardStrategyAdapter(positions)

        result = BacktestingService.run(
            prices=prices, strategy=adapter, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.num_trades == 0
        assert result.total_return == 0.0

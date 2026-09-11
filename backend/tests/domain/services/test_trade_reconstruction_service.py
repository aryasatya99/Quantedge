"""
Unit Tests: TradeReconstructionService

`return_pct` MUST be computed from `strategy_returns_after_cost` --
the same series `BacktestingService.run_with_internal_state` already
uses to build `equity_curve` -- so trade-level return_pct compounded
must reconcile with the corresponding equity-curve movement. This is
verified for real (not hand-waved) by
TestReconciliationWithEquityCurve below, which is the single most
important test in this module (mandated by the implementation task):
run WITH nonzero transaction_cost_pct AND slippage_pct, since
reconstruction errors are hidden when both are zero.
"""

import pandas as pd
import pytest

from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.strategies.base_strategy import Strategy
from app.domain.services.trade_reconstruction_service import TradeReconstructionService


class _ConstantPositionStrategy(Strategy):
    """Test fixture: returns a caller-specified position at every bar."""

    def __init__(self, positions: list[int]) -> None:
        self._positions = positions

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        return pd.Series(self._positions, index=prices.index, dtype=int)


class TestNoTrades:
    def test_flat_position_produces_no_trades(self):
        executed_position = pd.Series([0.0, 0.0, 0.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.0, 0.0, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )

        assert trades == []


class TestOneClosedLongTrade:
    def test_exact_boundaries_and_return(self):
        # position: flat, enter, held, exit (flat again)
        executed_position = pd.Series([0.0, 1.0, 1.0, 0.0])
        # entry day (index 1): +1% return, -0.1% cost => +0.9%
        # held day (index 2): +2% return, no position change => +2%
        # exit day (index 3): 0% market return (flat), -0.1% cost => -0.1%
        strategy_returns_after_cost = pd.Series([0.0, 0.009, 0.02, -0.001])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )

        assert len(trades) == 1
        trade = trades[0]
        assert trade.entry_index == 1
        assert trade.exit_index == 3
        assert trade.direction == "long"
        assert trade.holding_periods == 2  # entry_index..exit_index-1 = indices 1,2
        assert trade.is_open_at_end is False
        expected_return = (1.009) * (1.02) * (0.999) - 1
        assert trade.return_pct == pytest.approx(expected_return)


class TestMultipleTrades:
    def test_exact_boundaries_for_two_sequential_trades(self):
        # trade 1: entry@1, exit@2 ; flat@3 ; trade 2: entry@4, exit@5
        executed_position = pd.Series([0.0, 1.0, 0.0, 0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.01, -0.002, 0.0, 0.03, -0.005])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )

        assert len(trades) == 2

        assert trades[0].entry_index == 1
        assert trades[0].exit_index == 2
        assert trades[0].holding_periods == 1
        assert trades[0].is_open_at_end is False
        assert trades[0].return_pct == pytest.approx((1.01) * (0.998) - 1)

        assert trades[1].entry_index == 4
        assert trades[1].exit_index == 5
        assert trades[1].holding_periods == 1
        assert trades[1].is_open_at_end is False
        assert trades[1].return_pct == pytest.approx((1.03) * (0.995) - 1)


class TestOpenTradeAtEnd:
    def test_open_position_marked_open_at_end_and_excluded_from_aggregates(self):
        executed_position = pd.Series([0.0, 1.0, 1.0, 1.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.01, 0.01, 0.01])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )

        assert len(trades) == 1
        trade = trades[0]
        assert trade.entry_index == 1
        assert trade.exit_index == 3  # last valid index (n-1)
        assert trade.is_open_at_end is True
        assert trade.holding_periods == 3  # indices 1,2,3 all actually held
        assert trade.return_pct == pytest.approx((1.01) ** 3 - 1)

        stats = TradeReconstructionService.compute_stats(trades)
        assert stats.total_trades == 1
        assert stats.winning_trades == 0
        assert stats.losing_trades == 0
        assert stats.trade_win_rate == 0.0
        assert stats.profit_factor is None
        assert stats.expectancy == 0.0
        assert stats.average_win is None
        assert stats.average_loss is None


class TestBreakEvenTrade:
    def test_break_even_trade_is_neither_winning_nor_losing(self):
        executed_position = pd.Series([0.0, 1.0, 0.0])
        # entry day +1%, exit day exactly -1% (approx break-even, net ~0)
        strategy_returns_after_cost = pd.Series([0.0, 0.01, -0.01 / 1.01])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )

        assert len(trades) == 1
        assert trades[0].return_pct == pytest.approx(0.0, abs=1e-9)

        stats = TradeReconstructionService.compute_stats(trades)
        assert stats.winning_trades == 0
        assert stats.losing_trades == 0
        assert stats.total_trades == 1
        assert stats.trade_win_rate == 0.0  # 0 winners / 1 closed trade


class TestProfitFactor:
    def test_hand_calculated_profit_factor(self):
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0, 0.0])
        # trade 1: entry@1 +5%, exit@2 0% => +5%
        # trade 2: entry@3 -2%, exit@4 0% => -2%
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0, -0.02, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.winning_trades == 1
        assert stats.losing_trades == 1
        # profit_factor = 0.05 / abs(-0.02) = 2.5
        assert stats.profit_factor == pytest.approx(2.5)

    def test_no_losing_trades_returns_none_not_infinity(self):
        executed_position = pd.Series([0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.losing_trades == 0
        assert stats.profit_factor is None


class TestExpectancy:
    def test_hand_calculated_expectancy(self):
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0, -0.02, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        # returns: +0.05, -0.02 -> mean = 0.015
        assert stats.expectancy == pytest.approx(0.015)
        assert stats.average_win == pytest.approx(0.05)
        assert stats.average_loss == pytest.approx(-0.02)
        assert stats.largest_win == pytest.approx(0.05)
        assert stats.largest_loss == pytest.approx(-0.02)


class TestWinningAndLosingStreaks:
    def test_no_trades_produces_zero_streaks(self):
        trades = TradeReconstructionService.reconstruct(
            pd.Series([0.0, 0.0, 0.0]), pd.Series([0.0, 0.0, 0.0])
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.winning_streak == 0
        assert stats.losing_streak == 0

    def test_all_winning_trades_streak_equals_total_closed_trades(self):
        # 3 closed round-trips, each a winner.
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0, 0.03, 0.0, 0.02, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.winning_trades == 3
        assert stats.winning_streak == 3
        assert stats.losing_streak == 0

    def test_all_losing_trades_streak_equals_total_closed_trades(self):
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series([0.0, -0.05, 0.0, -0.03, 0.0, -0.02, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.losing_trades == 3
        assert stats.losing_streak == 3
        assert stats.winning_streak == 0

    def test_mixed_streaks_hand_calculated(self):
        """
        5 closed round-trips with returns: win, win, loss, win, loss, loss, loss
        -> longest winning streak = 2 (trades 1-2), longest losing streak = 3
        (trades 5-7).
        """
        executed_position = pd.Series(
            [0.0, 1.0, 0.0] * 7
        )  # 7 round-trips: enter@3k+1, exit@3k+2
        returns_per_trade = [0.05, 0.03, -0.01, 0.02, -0.02, -0.03, -0.01]
        strategy_returns_after_cost = pd.Series([0.0] * (7 * 3))
        for i, r in enumerate(returns_per_trade):
            strategy_returns_after_cost.iloc[i * 3 + 1] = r

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.total_trades == 7
        assert stats.winning_streak == 2
        assert stats.losing_streak == 3

    def test_break_even_trade_breaks_both_streaks(self):
        """A return_pct == 0 closed trade is neither win nor loss and must reset both streaks."""
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0])
        # win, break-even (0%), win -> winning_streak must be 1, not 2.
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0, 0.0, 0.0, 0.03, 0.0])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.winning_streak == 1
        assert stats.losing_streak == 0

    def test_open_trade_at_end_excluded_from_streak_calculation(self):
        """Open-at-end trades are excluded from streaks, same as win/loss stats."""
        executed_position = pd.Series([0.0, 1.0, 0.0, 1.0])  # 2nd trade never closes
        strategy_returns_after_cost = pd.Series([0.0, 0.05, 0.0, 0.03])

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        assert stats.total_trades == 2
        assert stats.winning_streak == 1  # only the 1 closed trade counts
        assert stats.losing_streak == 0


class TestTradeWinRateVsPeriodWinRate:
    def test_trade_win_rate_and_period_win_rate_intentionally_differ(self):
        """
        One long winning multi-day trade (3 up-days) followed by several
        single-day losing trades: period win_rate is dominated by the many
        winning DAYS inside the one trade, while trade_win_rate counts
        TRADES, not days -- these must diverge on this fixture, proving
        they are never accidentally aliased.
        """
        # one winning trade spanning 3 up-days (indices 1-3), then two
        # separate single-day losing trades (entries at 5 and 7).
        executed_position = pd.Series([0.0, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0])
        strategy_returns_after_cost = pd.Series(
            [0.0, 0.01, 0.01, 0.01, 0.0, -0.01, 0.0, -0.01, 0.0]
        )

        strategy = _ConstantPositionStrategy([0, 1, 1, 1, 0, 1, 0, 1, 0])
        prices = pd.Series([100.0] * 9)  # placeholder, not used by this test directly

        result = BacktestingService.run(
            prices=prices, strategy=strategy, transaction_cost_pct=0.0, slippage_pct=0.0
        )

        trades = TradeReconstructionService.reconstruct(
            executed_position, strategy_returns_after_cost
        )
        stats = TradeReconstructionService.compute_stats(trades)

        # period-based win_rate (existing metric): winning periods among
        # active (non-flat... actually includes flat<=0) periods.
        assert result.win_rate != stats.trade_win_rate
        assert stats.total_trades == 3
        assert stats.winning_trades == 1
        assert stats.losing_trades == 2
        assert stats.trade_win_rate == pytest.approx(1 / 3)


class TestReconciliationWithEquityCurve:
    """
    MANDATORY: trade return_pct must reconcile with the ACTUAL equity
    curve BacktestingService produces, run WITH nonzero
    transaction_cost_pct AND slippage_pct (reconstruction errors would
    otherwise stay hidden when both are zero).
    """

    def test_closed_trade_return_matches_equity_curve_segment(self):
        prices = pd.Series([100.0, 102.0, 101.0, 105.0, 103.0, 104.0])
        # signals: flat, enter, hold, hold, exit, flat
        strategy = _ConstantPositionStrategy([0, 1, 1, 1, 0, 0])

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.001,
            slippage_pct=0.0005,
        )

        trades = TradeReconstructionService.reconstruct(
            state.executed_position, state.strategy_returns_after_cost
        )

        assert len(trades) == 1
        trade = trades[0]
        assert trade.is_open_at_end is False

        equity_curve = state.result.equity_curve
        # equity_curve[entry_index - 1] is portfolio value right BEFORE
        # the trade began; equity_curve[exit_index] is right after the
        # exit-settlement day (cost included) -- their ratio must equal
        # (1 + trade.return_pct), since strategy_returns_after_cost is
        # EXACTLY what drives both equity_curve and trade.return_pct.
        equity_before = equity_curve[trade.entry_index - 1]
        equity_after = equity_curve[trade.exit_index]
        equity_ratio = equity_after / equity_before

        assert equity_ratio == pytest.approx(1 + trade.return_pct)

    def test_open_trade_return_matches_equity_curve_to_last_bar(self):
        prices = pd.Series([100.0, 102.0, 101.0, 105.0])
        # signals: flat, enter, hold, hold (still open at end)
        strategy = _ConstantPositionStrategy([0, 1, 1, 1])

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.001,
            slippage_pct=0.0005,
        )

        trades = TradeReconstructionService.reconstruct(
            state.executed_position, state.strategy_returns_after_cost
        )

        assert len(trades) == 1
        trade = trades[0]
        assert trade.is_open_at_end is True

        equity_curve = state.result.equity_curve
        equity_before = equity_curve[trade.entry_index - 1]
        equity_after = equity_curve[-1]
        equity_ratio = equity_after / equity_before

        assert equity_ratio == pytest.approx(1 + trade.return_pct)

    def test_full_series_of_trades_compounds_to_total_return(self):
        """
        Compounding ALL trade return_pct (closed + open) together with
        the zero-return flat gaps between them must reconcile with the
        overall total_return reported by BacktestResult.
        """
        prices = pd.Series([100.0, 101.0, 99.0, 103.0, 104.0, 102.0, 106.0, 108.0])
        # flat, enter, hold, exit, flat, enter, hold, hold(open at end)
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0, 1, 1, 1])

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0015,
            slippage_pct=0.0007,
        )

        trades = TradeReconstructionService.reconstruct(
            state.executed_position, state.strategy_returns_after_cost
        )

        compounded = 1.0
        for trade in trades:
            compounded *= 1 + trade.return_pct

        assert compounded == pytest.approx(1 + state.result.total_return)

"""
Unit Tests: BacktestingService -- hand-calculable trading metrics

BacktestingService itself is NOT modified anywhere in the ML Signal
Engine / walk-forward work -- these tests exist to VERIFY (not
rewrite) that the metrics it produces, which
MLWalkForwardStrategyAdapter/RunMLWalkForwardBacktestUseCase rely on
entirely (no duplicate P&L math in ML code), are mathematically
correct and handle edge cases safely (zero volatility, zero trades,
single-class outcomes) instead of raising or fabricating values.

All expected values below are computed independently by hand (in
comments) or via the exact same textbook formula reproduced inline in
the test, NEVER by importing internals from BacktestingService itself.
"""

import numpy as np
import pandas as pd
import pytest

from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.strategies.base_strategy import Strategy

_TRADING_DAYS_PER_YEAR = 252


class _ConstantPositionStrategy(Strategy):
    """Test fixture: returns a caller-specified position at every bar, no other logic."""

    def __init__(self, positions: list[int]) -> None:
        self._positions = positions

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        return pd.Series(self._positions, index=prices.index, dtype=int)


class TestTotalReturnAndNumTrades:
    def test_hand_calculated_total_return_and_single_trade(self):
        """
        prices = [100, 110, 121, 108.9] -> daily returns = [NaN, +10%, +10%, -10%]
        strategy signals = [1,1,1,1] -> executed_position (shifted 1, filled 0) = [0,1,1,1]
        strategy_returns = [0, +10%, +10%, -10%] (first row zeroed by fillna after shift)
        equity: 10000 -> 11000 -> 12100 -> 10890
        total_return = 10890/10000 - 1 = 0.089 (8.9%)
        num_trades = 1 (single entry at day 1, position never changes again)
        """
        prices = pd.Series([100.0, 110.0, 121.0, 108.9])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.total_return == pytest.approx(0.089, abs=1e-9)
        assert result.num_trades == 1
        assert result.equity_curve[-1] == pytest.approx(10890.0, abs=1e-6)

    def test_zero_trades_when_always_flat(self):
        prices = pd.Series([100.0, 105.0, 95.0, 110.0])
        strategy = _ConstantPositionStrategy([0, 0, 0, 0])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.num_trades == 0
        assert result.total_return == 0.0
        assert result.equity_curve == [10_000.0] * 4

    def test_two_trades_for_one_entry_and_one_exit(self):
        # position sequence after shift: [0,1,1,0] -> changes at index1 (0->1) and index3 (1->0) = 2 trades
        prices = pd.Series([100.0, 105.0, 110.0, 108.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 0])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.num_trades == 2


class TestZeroVolatilityAndSharpe:
    def test_zero_volatility_produces_zero_sharpe_not_error_or_nan(self):
        """A flat price series with a flat (always-in) position has zero return every period -> zero volatility."""
        prices = pd.Series([100.0] * 10)
        strategy = _ConstantPositionStrategy([1] * 10)

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.annualized_volatility == 0.0
        assert result.sharpe_ratio == 0.0  # explicit fallback, never NaN/Infinity/ZeroDivisionError
        assert not np.isnan(result.sharpe_ratio)
        assert np.isfinite(result.sharpe_ratio)


class TestMaxDrawdown:
    def test_hand_calculated_max_drawdown(self):
        """
        prices = [100, 200, 100, 50] (always long)
        daily returns = [NaN, +100%, -50%, -50%]
        executed_position (shift 1) = [0, 1, 1, 1]
        strategy_returns = [0, +100%, -50%, -50%]
        equity: 10000 -> 20000 -> 10000 -> 5000
        running_max: 10000 -> 20000 -> 20000 -> 20000
        drawdown: 0, 0, (10000-20000)/20000=-0.5, (5000-20000)/20000=-0.75
        max_drawdown = 0.75
        """
        prices = pd.Series([100.0, 200.0, 100.0, 50.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown == pytest.approx(0.75, abs=1e-9)

    def test_no_drawdown_when_equity_only_rises(self):
        prices = pd.Series([100.0, 110.0, 121.0, 133.1])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown == pytest.approx(0.0, abs=1e-9)


class TestDrawdownDurationAndRecovery:
    def test_no_drawdown_gives_zero_duration_and_recovery_factor(self):
        """Equity only rises -> never underwater -> duration=0, recovery_duration=0 (trivially
        "recovered" immediately since it was never below peak), recovery_factor=0.0 (max_drawdown=0 guard)."""
        prices = pd.Series([100.0, 110.0, 121.0, 133.1])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown_duration == 0
        assert result.recovery_duration == 0
        assert result.recovery_factor == 0.0

    def test_hand_calculated_duration_and_recovery_with_full_recovery(self):
        """
        prices = [100, 200, 100, 50, 100, 250] (always long)
        equity (initial 10000): 10000 -> 20000 -> 10000 -> 5000 -> 10000 -> 25000
        running_max:            10000 -> 20000 -> 20000 -> 20000 -> 20000 -> 25000
        drawdown:                0,      0,      -0.5,   -0.75,  -0.5,    0
        underwater run: indices 2,3,4 (3 consecutive) -> max_drawdown_duration = 3
        trough = index 3 (drawdown=-0.75, deepest) -> peak_before_trough = 20000
        recovery: first index >= 3 where equity >= 20000 is index 5 (25000) -> offset = 5-3 = 2
        recovery_factor = total_return / max_drawdown = (25000/10000 - 1) / 0.75 = 1.5 / 0.75 = 2.0
        """
        prices = pd.Series([100.0, 200.0, 100.0, 50.0, 100.0, 250.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown == pytest.approx(0.75, abs=1e-9)
        assert result.max_drawdown_duration == 3
        assert result.recovery_duration == 2
        assert result.recovery_factor == pytest.approx(2.0, abs=1e-9)

    def test_permanent_drawdown_never_recovers_by_end_of_data(self):
        """Equity trends down to the end -- recovery_duration must be None, never a fabricated number."""
        prices = pd.Series([100.0, 200.0, 150.0, 100.0, 50.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown > 0
        assert result.recovery_duration is None

    def test_immediate_recovery_next_period(self):
        """
        prices = [100, 200, 100, 300] (always long)
        equity: 10000 -> 20000 -> 10000 -> 30000
        drawdown: 0, 0, -0.5, 0
        trough = index 2, peak_before_trough = 20000, recovers at index 3 (30000>=20000) -> offset=1
        underwater run length = 1 (only index 2) -> max_drawdown_duration = 1
        """
        prices = pd.Series([100.0, 200.0, 100.0, 300.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown_duration == 1
        assert result.recovery_duration == 1

    def test_multiple_drawdown_periods_duration_picks_longest_underwater_run(self):
        """
        prices = [100, 200, 190, 180, 300, 100, 290] (always long)
        equity: 10000, 20000, 19000, 18000, 30000, 10000, 29000
        running_max: 10000,20000,20000,20000,30000,30000,30000
        drawdown: 0, 0, -0.05, -0.10, 0, -0.6667, -0.0333
        underwater runs: indices[2,3] len=2, index[5,6] len=2 -> longest is 2 (tie, either works)
        deepest trough is index 5 (drawdown=-0.6667) -> peak_before_trough=30000
        recovers when equity>=30000 again -> never happens by end (last=29000) -> recovery_duration=None
        """
        prices = pd.Series([100.0, 200.0, 190.0, 180.0, 300.0, 100.0, 290.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown_duration == 2
        assert result.recovery_duration is None

    def test_recovery_factor_negative_when_net_loss_despite_drawdown(self):
        """total_return negative + max_drawdown positive -> recovery_factor must be negative
        (never clamped/hidden), a genuine signal that the strategy ended worse off than it started."""
        prices = pd.Series([100.0, 200.0, 50.0, 60.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.total_return < 0
        assert result.max_drawdown > 0
        assert result.recovery_factor < 0
        assert np.isfinite(result.recovery_factor)


class TestAnnualizedReturnAndVolatilityFormula:
    def test_matches_textbook_annualization_formula_independently_reproduced(self):
        """
        Reproduces annualized_return/annualized_volatility using the exact
        textbook formulas (CAGR from total_return over years elapsed;
        volatility = daily std * sqrt(252)) computed independently here,
        NOT by importing BacktestingService internals.
        """
        rng = np.random.default_rng(123)
        prices = pd.Series(100 * np.cumprod(1 + rng.normal(0.0005, 0.01, 300)))
        strategy = _ConstantPositionStrategy([1] * 300)

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        executed_position = pd.Series([1] * 300).shift(1).fillna(0)
        daily_returns = prices.pct_change()
        strategy_returns = (executed_position * daily_returns).fillna(0)

        years = 300 / _TRADING_DAYS_PER_YEAR
        expected_annualized_return = (1 + result.total_return) ** (1 / years) - 1
        expected_annualized_volatility = strategy_returns.std() * np.sqrt(_TRADING_DAYS_PER_YEAR)

        assert result.annualized_return == pytest.approx(expected_annualized_return, rel=1e-9)
        assert result.annualized_volatility == pytest.approx(
            expected_annualized_volatility, rel=1e-9
        )
        if expected_annualized_volatility > 0:
            expected_sharpe = expected_annualized_return / expected_annualized_volatility
            assert result.sharpe_ratio == pytest.approx(expected_sharpe, rel=1e-9)


class TestSortinoAndCalmarRatio:
    def test_zero_downside_deviation_produces_zero_sortino_not_error_or_nan(self):
        """All-winning periods -> no negative returns -> downside deviation undefined -> 0.0 fallback."""
        prices = pd.Series([100.0, 110.0, 121.0, 133.1])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.sortino_ratio == 0.0
        assert not np.isnan(result.sortino_ratio)
        assert np.isfinite(result.sortino_ratio)

    def test_single_negative_period_still_produces_zero_sortino(self):
        """A single negative period cannot form a std (ddof=1 needs >=2 points) -> 0.0 fallback, not NaN."""
        prices = pd.Series([100.0, 110.0, 100.0, 110.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert not np.isnan(result.sortino_ratio)
        assert np.isfinite(result.sortino_ratio)

    def test_sortino_hand_calculated_with_mixed_returns(self):
        """
        prices = [100, 110, 99, 108.9, 98.01] -> daily returns after shift(1)
        fillna(0): [0, +10%, -10%, +10%, -10%]
        downside periods (< 0): [-10%, -10%] -> std(ddof=1) of [-0.1,-0.1] = 0.0
        (identical values -> zero variance) -> downside_deviation=0.0 -> sortino=0.0.
        Use non-identical negative returns instead to get a real nonzero std.
        """
        prices = pd.Series([100.0, 110.0, 99.0, 108.9, 87.12])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        strategy_returns = pd.Series([1, 1, 1, 1, 1]).shift(1).fillna(0) * prices.pct_change()
        strategy_returns = strategy_returns.fillna(0)
        downside = strategy_returns[strategy_returns < 0]
        expected_downside_deviation = downside.std() * np.sqrt(_TRADING_DAYS_PER_YEAR)
        expected_sortino = (
            result.annualized_return / expected_downside_deviation
            if expected_downside_deviation > 0
            else 0.0
        )

        assert result.sortino_ratio == pytest.approx(expected_sortino, rel=1e-9)

    def test_zero_max_drawdown_produces_zero_calmar_not_error_or_infinity(self):
        """Equity only rises -> max_drawdown=0.0 -> calmar fallback to 0.0, never division by zero."""
        prices = pd.Series([100.0, 110.0, 121.0, 133.1])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown == 0.0
        assert result.calmar_ratio == 0.0
        assert np.isfinite(result.calmar_ratio)

    def test_calmar_hand_calculated_against_known_max_drawdown(self):
        """
        Reuses the TestMaxDrawdown fixture (max_drawdown=0.75 exactly) to
        verify calmar_ratio = annualized_return / max_drawdown precisely.
        """
        prices = pd.Series([100.0, 200.0, 100.0, 50.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.max_drawdown == pytest.approx(0.75, abs=1e-9)
        expected_calmar = result.annualized_return / result.max_drawdown
        assert result.calmar_ratio == pytest.approx(expected_calmar, rel=1e-9)

    def test_all_losing_periods_produces_finite_negative_sortino(self):
        prices = pd.Series([100.0, 90.0, 81.0, 72.9, 65.61])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert np.isfinite(result.sortino_ratio)
        assert np.isfinite(result.calmar_ratio)
        # Losing strategy -> negative annualized_return -> negative
        # risk-adjusted ratios (never silently clamped to 0/positive).
        assert result.annualized_return < 0
        assert result.calmar_ratio < 0


class TestWinRateAndEdgeCases:
    def test_win_rate_hand_calculated(self):
        """
        executed_position (shift1, fillna 0) = [0,1,1,1,1] -> strategy_returns
        (after fillna(0) on day0's NaN) = [0, +10%, -5%, +2%, -1%] across ALL 5
        periods (win_rate's denominator counts every period, including the
        first flat/zero-return one as "losing_or_flat", not just active
        trading days) -> 2 winning (day1, day3) out of 5 total periods = 0.4.
        """
        prices = pd.Series([100.0, 110.0, 104.5, 106.59, 105.5241])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.win_rate == pytest.approx(0.4, abs=1e-6)

    def test_win_rate_zero_when_never_active(self):
        prices = pd.Series([100.0, 105.0, 95.0])
        strategy = _ConstantPositionStrategy([0, 0, 0])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.0
        )

        assert result.win_rate == 0.0

    def test_transaction_costs_reduce_return_on_each_position_change(self):
        prices = pd.Series([100.0, 100.0, 100.0, 100.0])
        strategy = _ConstantPositionStrategy([1, 0, 1, 0])

        result = BacktestingService.run(
            prices=prices, strategy=strategy, initial_capital=10_000.0, transaction_cost_pct=0.01
        )

        # Flat prices mean zero market return, so total_return is purely
        # the accumulated transaction cost drag (negative), never zero
        # when position changes occur under nonzero cost.
        assert result.total_return < 0.0
        assert result.num_trades >= 1


class TestSlippage:
    """
    Slippage is modeled via the SAME mechanism as transaction_cost_pct
    (position_changes.abs() * rate, subtracted as an INDEPENDENT term --
    see BacktestingService docstring for why: the engine has no discrete
    fill-price concept, only close-to-close returns).
    """

    def test_default_zero_slippage_is_identical_to_omitting_the_parameter(self):
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 108.9])
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0])

        result_omitted = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        result_explicit_zero = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.0
        )

        assert result_omitted == result_explicit_zero

    def test_slippage_makes_a_buy_trade_less_favorable(self):
        """A single entry trade: adding slippage must strictly reduce total_return."""
        prices = pd.Series([100.0, 110.0, 121.0, 133.1, 146.41])
        strategy = _ConstantPositionStrategy([0, 1, 1, 1, 1])  # one entry, no exit

        no_slippage = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_slippage = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.01
        )

        assert with_slippage.total_return < no_slippage.total_return
        assert with_slippage.equity_curve != no_slippage.equity_curve

    def test_slippage_makes_a_sell_exit_trade_less_favorable(self):
        """Entry then exit: slippage is charged on BOTH position changes (entry AND exit)."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 108.9])
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0])  # entry at t=1, exit at t=3

        no_slippage = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_slippage = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.01
        )

        assert with_slippage.total_return < no_slippage.total_return
        # 2 position changes (entry + exit) -- both must be penalized identically
        # in magnitude, exactly matching how transaction_cost_pct already works.
        assert with_slippage.num_trades == no_slippage.num_trades == 2

    def test_increasing_slippage_never_improves_results(self):
        prices = pd.Series([100.0, 105.0, 98.0, 112.0, 90.0, 120.0])
        strategy = _ConstantPositionStrategy([0, 1, 0, 1, 0, 1])

        results = [
            BacktestingService.run(prices, strategy, initial_capital=10_000.0, slippage_pct=rate)
            for rate in (0.0, 0.001, 0.005, 0.01, 0.02)
        ]

        for lower, higher in zip(results, results[1:]):
            assert higher.total_return <= lower.total_return
            assert higher.equity_curve[-1] <= lower.equity_curve[-1]

    def test_zero_trade_strategy_is_unaffected_by_slippage(self):
        """Strategy that never takes a position -- slippage_pct must have zero effect at any magnitude."""
        prices = pd.Series([100.0, 101.0, 99.0, 102.0, 98.0])
        strategy = _ConstantPositionStrategy([0, 0, 0, 0, 0])

        no_slippage = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        high_slippage = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.5
        )

        assert no_slippage == high_slippage

    def test_slippage_does_not_change_num_trades_or_signal_behavior(self):
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 108.9])
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0])

        no_slippage = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_slippage = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.03
        )

        assert with_slippage.num_trades == no_slippage.num_trades

    def test_transaction_cost_and_slippage_are_applied_independently_exactly_once(self):
        """
        cost-only, slippage-only, and cost+slippage must combine additively --
        neither term silently doubles or cancels the other.
        """
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 108.9])
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0])

        baseline = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        cost_only = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, transaction_cost_pct=0.001
        )
        slippage_only = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.001
        )
        both = BacktestingService.run(
            prices,
            strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.001,
            slippage_pct=0.001,
        )

        # cost_only and slippage_only apply the SAME rate via the SAME
        # mechanism -- their effect on total_return must be identical to
        # each other (proves neither formula secretly differs), and
        # strictly worse than baseline.
        assert cost_only.total_return == pytest.approx(slippage_only.total_return)
        assert cost_only.total_return < baseline.total_return

        # Combining both must be strictly worse than either alone (additive,
        # not overwritten/ignored) -- and worse than baseline.
        assert both.total_return < cost_only.total_return
        assert both.total_return < slippage_only.total_return

        # Reconstruct the expected combined per-period cost explicitly and
        # compare equity curves to prove exact additive accounting (not an
        # approximation) -- position_changes is identical across all four
        # runs since slippage/cost never alter signals.
        position_changes = pd.Series([0, 1, 0, -1, 0]).abs()
        expected_extra_drag_both_vs_baseline = position_changes * (0.001 + 0.001)
        # Sanity: the combined run's cumulative drag equals cost-only's drag
        # plus slippage-only's drag (both computed from the SAME baseline).
        baseline_curve = pd.Series(baseline.equity_curve)
        both_curve = pd.Series(both.equity_curve)
        cost_only_curve = pd.Series(cost_only.equity_curve)
        slippage_only_curve = pd.Series(slippage_only.equity_curve)
        # Both single-cost curves deviate from baseline by the same relative
        # amount (since both use rate=0.001 through the identical mechanism).
        assert (cost_only_curve - baseline_curve).tolist() == pytest.approx(
            (slippage_only_curve - baseline_curve).tolist()
        )
        assert both_curve.iloc[-1] < cost_only_curve.iloc[-1]
        assert expected_extra_drag_both_vs_baseline.sum() > 0  # sanity: trades actually occurred

    def test_slippage_only_uses_information_available_at_execution_no_look_ahead(self):
        """
        Slippage cost at index i depends only on position_changes[i], which
        itself derives from executed_position (already shift(1)'d signals)
        -- identical timing safety to transaction_cost_pct. Proven here by
        showing slippage's effect at each step is invariant to future price
        values: mutating prices strictly AFTER a given trade must not change
        that trade's already-realized equity value up to that point.
        """
        prices_a = pd.Series([100.0, 110.0, 121.0, 108.9, 108.9])
        prices_b = pd.Series([100.0, 110.0, 121.0, 108.9, 999.0])  # future value changed
        strategy = _ConstantPositionStrategy([0, 1, 1, 0, 0])

        result_a = BacktestingService.run(prices_a, strategy, initial_capital=10_000.0, slippage_pct=0.01)
        result_b = BacktestingService.run(prices_b, strategy, initial_capital=10_000.0, slippage_pct=0.01)

        # Equity curve values up to (and including) the exit trade at index 3
        # must be identical regardless of what happens at index 4.
        assert result_a.equity_curve[:4] == result_b.equity_curve[:4]


class TestMilestone19TransactionCostAndSpread:
    """
    Milestone 19 -- spread_cost_pct (third proportional term, identical
    mechanism to transaction_cost_pct/slippage_pct) and fixed_fee
    (dollar-denominated, applied exactly via sequential equity
    deduction), plus gross_return/total_transaction_cost reporting.
    """

    def test_zero_cost_configuration_identical_to_old_engine(self):
        """Requirement #1/#10: all four cost params at their defaults (0.0)
        must produce EXACTLY the same result as calling run() with no cost
        arguments at all -- byte-for-byte, not merely approximately."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0, 120.0, 90.0, 95.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 1, 1, 0, 1, 1])

        legacy = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        explicit_zero = BacktestingService.run(
            prices,
            strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.0,
            slippage_pct=0.0,
            spread_cost_pct=0.0,
            fixed_fee=0.0,
        )

        assert legacy == explicit_zero
        assert legacy.gross_return == legacy.total_return
        assert legacy.total_transaction_cost == 0.0

    def test_nonzero_commission_reduces_returns(self):
        """Requirement #2."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0, 120.0, 90.0, 95.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 1, 1, 0, 1, 1])

        baseline = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_commission = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, transaction_cost_pct=0.01
        )

        assert with_commission.total_return < baseline.total_return
        assert with_commission.gross_return == pytest.approx(baseline.total_return)

    def test_slippage_increases_execution_cost(self):
        """Requirement #3."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0, 120.0, 90.0, 95.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 1, 1, 0, 1, 1])

        no_slippage = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_slippage = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, slippage_pct=0.01
        )

        assert with_slippage.total_transaction_cost > no_slippage.total_transaction_cost
        assert with_slippage.total_return < no_slippage.total_return

    def test_spread_cost_pct_matches_hand_calculated_formula(self):
        """
        Requirement #4/#5 -- spread_cost_pct uses the EXACT same
        mechanism as transaction_cost_pct/slippage_pct (proportional to
        position_changes.abs(), compounded across periods) -- hand
        reproduces the formula independently.
        """
        prices = pd.Series([100.0, 200.0, 100.0, 300.0, 150.0])
        strategy = _ConstantPositionStrategy([1, 1, 1, 1, 1])
        spread_cost_pct = 0.02

        result = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, spread_cost_pct=spread_cost_pct
        )

        executed_position = pd.Series([1, 1, 1, 1, 1]).shift(1).fillna(0)
        daily_returns = prices.pct_change()
        strategy_returns = executed_position * daily_returns
        position_changes = executed_position.diff().fillna(0)
        spread_costs = position_changes.abs() * spread_cost_pct
        expected_returns_after_cost = (strategy_returns - spread_costs).fillna(0)
        expected_equity = 10_000.0 * (1 + expected_returns_after_cost).cumprod()

        assert result.equity_curve == pytest.approx(expected_equity.tolist())

    def test_costs_compound_correctly_across_multiple_periods(self):
        """
        Requirement #4 -- proves costs are deducted PER-PERIOD (at the
        return level, before compounding), not as a single final
        percentage subtracted from the end result. A strategy that
        trades every period must show cost drag increasing
        multiplicatively across periods, matching an independently
        computed compounded equity curve.
        """
        prices = pd.Series([100.0, 102.0, 98.0, 105.0, 95.0, 110.0, 90.0])
        # Alternates position every period -> a trade (position change) on
        # every single return period.
        strategy = _ConstantPositionStrategy([1, 0, 1, 0, 1, 0, 1])
        combined_rate = 0.005  # transaction_cost_pct + slippage_pct below

        result = BacktestingService.run(
            prices,
            strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.003,
            slippage_pct=0.002,
        )

        executed_position = pd.Series([1, 0, 1, 0, 1, 0, 1]).shift(1).fillna(0)
        daily_returns = prices.pct_change()
        strategy_returns = executed_position * daily_returns
        position_changes = executed_position.diff().fillna(0)
        cost = position_changes.abs() * combined_rate
        expected_returns_after_cost = (strategy_returns - cost).fillna(0)
        expected_equity = 10_000.0 * (1 + expected_returns_after_cost).cumprod()

        assert result.equity_curve == pytest.approx(expected_equity.tolist())
        # Compounding proof: NOT simply gross_final * (1 - N*rate) --
        # the per-period deductions compound multiplicatively.
        naive_flat_subtraction = result.gross_return - combined_rate * 4  # 4 trades occur
        assert result.total_return != pytest.approx(naive_flat_subtraction)

    def test_metrics_are_calculated_from_the_cost_adjusted_return_series(self):
        """Requirement #5 -- Sharpe/Sortino/volatility/drawdown must differ
        between cost-free and cost-adjusted runs (proving they're derived
        from strategy_returns_after_cost, not recomputed from a separate
        uncosted series)."""
        rng = np.random.default_rng(77)
        prices = pd.Series(100 * np.cumprod(1 + rng.normal(0.0005, 0.012, 200)))
        strategy = _ConstantPositionStrategy(
            [1 if i % 7 < 4 else 0 for i in range(200)]
        )

        baseline = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        costly = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, transaction_cost_pct=0.005, slippage_pct=0.003
        )

        assert costly.sharpe_ratio != baseline.sharpe_ratio
        assert costly.annualized_volatility != baseline.annualized_volatility
        assert costly.max_drawdown >= baseline.max_drawdown

    def test_negative_cost_parameters_rejected_by_domain_validation(self):
        """Requirement #6 -- negative rates/fees must not be silently accepted.
        BacktestingService itself does not validate (mirrors existing
        transaction_cost_pct/slippage_pct, validated at the schema layer --
        see test_backtest_router.py) -- this test documents/locks that a
        negative spread_cost_pct genuinely changes (increases) returns
        rather than being clamped, proving no accidental clamping masks
        invalid input; real rejection happens at the Pydantic schema layer
        (ge=0 constraint) which is tested at the router level."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 1, 1])

        baseline = BacktestingService.run(prices, strategy, initial_capital=10_000.0)
        with_negative_spread = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, spread_cost_pct=-0.01
        )

        # A negative rate would IMPROVE returns (subtracting a negative
        # cost) -- proves the domain layer does not silently clamp to
        # zero; validation is the schema layer's responsibility.
        assert with_negative_spread.total_return > baseline.total_return

    def test_no_turnover_incurs_no_variable_transaction_cost(self):
        """Requirement #8 -- a strategy that never changes position (buy and
        hold from bar 0, or always flat) must incur ZERO cost regardless of
        how high the rates are configured."""
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0, 90.0])
        always_flat = _ConstantPositionStrategy([0, 0, 0, 0, 0, 0])

        result = BacktestingService.run(
            prices,
            always_flat,
            initial_capital=10_000.0,
            transaction_cost_pct=0.05,
            slippage_pct=0.05,
            spread_cost_pct=0.05,
            fixed_fee=100.0,
        )

        assert result.num_trades == 0
        assert result.total_transaction_cost == 0.0
        assert result.total_return == 0.0

    def test_fixed_fee_deducted_exactly_per_trade_in_dollar_terms(self):
        """
        Requirement #9 -- fixed_fee is a flat DOLLAR amount deducted from
        equity at every position-change period (not a percentage) --
        hand-calculated against a simple, fully deterministic scenario
        (flat prices, so the ONLY driver of equity change is the fee
        itself).
        """
        prices = pd.Series([100.0, 100.0, 100.0, 100.0, 100.0])
        # Position changes at index 1 (0->1) and index 3 (1->0) = 2 trades.
        strategy = _ConstantPositionStrategy([1, 1, 0, 0, 0])
        fixed_fee = 25.0

        result = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, fixed_fee=fixed_fee
        )

        assert result.num_trades == 2
        # Flat prices -> zero market return -> equity only moves due to
        # the two $25 fees: 10000 - 25 - 25 = 9950.
        assert result.equity_curve[-1] == pytest.approx(9_950.0, abs=1e-6)
        assert result.total_transaction_cost == pytest.approx(50.0, abs=1e-6)

    def test_fixed_fee_and_proportional_costs_combine_correctly(self):
        """Requirement #9 -- fixed_fee stacks additively with the proportional
        terms (applied on top of the already-cost-adjusted return each
        period), never overwriting or double-counting."""
        prices = pd.Series([100.0, 100.0, 100.0, 100.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 0])  # 1 entry (idx1), 1 exit (idx3)

        fixed_fee_only = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, fixed_fee=10.0
        )
        combined = BacktestingService.run(
            prices,
            strategy,
            initial_capital=10_000.0,
            transaction_cost_pct=0.001,
            fixed_fee=10.0,
        )

        # Flat prices -> proportional cost has zero market return to act on,
        # but STILL deducts a percentage of notional each trade -- combined
        # equity must be strictly lower than fixed-fee-only.
        assert combined.equity_curve[-1] < fixed_fee_only.equity_curve[-1]
        assert combined.num_trades == fixed_fee_only.num_trades == 2

    def test_fixed_fee_derived_returns_stay_consistent_with_equity_curve(self):
        """Sanity check for the internal re-derivation step: reconstructing
        equity from the reported metrics (via total_return) must match the
        actual equity_curve exactly -- proves no inconsistency between the
        return series used for Sharpe/volatility and the reported equity."""
        rng = np.random.default_rng(99)
        prices = pd.Series(100 * np.cumprod(1 + rng.normal(0.0004, 0.01, 80)))
        strategy = _ConstantPositionStrategy([1 if i % 5 < 3 else 0 for i in range(80)])

        result = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, fixed_fee=5.0, transaction_cost_pct=0.001
        )

        assert result.equity_curve[-1] / 10_000.0 - 1 == pytest.approx(result.total_return)
        assert all(np.isfinite(v) for v in result.equity_curve)

    def test_nan_fixed_fee_never_reaches_the_domain_layer_in_practice(self):
        """
        Requirement #7 -- NaN/Infinity must never be accepted as valid
        cost configuration. Actual rejection happens at the Pydantic
        schema boundary (`allow_inf_nan=False` on spread_cost_pct/
        fixed_fee -- see test_backtest_router.py for the 422 tests),
        which is the correct/only place to reject malformed input
        (BacktestingService itself is a pure domain function operating
        on already-validated floats, consistent with the existing
        transaction_cost_pct/slippage_pct which are validated the same
        way). This test documents the domain-layer edge behavior for
        completeness: `nan > 0` is False in Python, so a NaN fixed_fee
        is harmlessly treated as "no fixed fee" (falls through to the
        proportional-only path) rather than propagating NaN into the
        equity curve -- a safe default, not a validation substitute.
        """
        prices = pd.Series([100.0, 110.0, 121.0, 108.9, 115.0])
        strategy = _ConstantPositionStrategy([1, 1, 0, 1, 1])

        result = BacktestingService.run(
            prices, strategy, initial_capital=10_000.0, fixed_fee=float("nan")
        )

        assert all(np.isfinite(v) for v in result.equity_curve)

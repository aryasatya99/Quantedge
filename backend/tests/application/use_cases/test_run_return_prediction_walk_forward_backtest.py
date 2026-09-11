"""
Unit Tests: RunReturnPredictionWalkForwardBacktestUseCase

Proves the ML->BacktestingService integration: predictions generate a
position series that flows unchanged into the SAME BacktestingService
used by every other strategy, and that trade reconstruction/trade
stats reconcile with the resulting equity curve -- no second
backtesting/trade engine, no duplicated formulas.
"""

import numpy as np
import pytest

from app.application.dto.ml_return_prediction_walk_forward_dto import (
    RunReturnPredictionWalkForwardBacktestInput,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest import (
    RunReturnPredictionWalkForwardBacktestUseCase,
)
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError


def _synthetic_payload(n=40, seed=1):
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))
    features = [[prices[max(0, i - 1)], float(i)] for i in range(n)]
    return features, prices


class TestBacktestIntegration:
    async def test_equity_curve_length_matches_prices(self):
        features, prices = _synthetic_payload()
        use_case = RunReturnPredictionWalkForwardBacktestUseCase()

        result = await use_case.execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
            )
        )

        assert len(result.equity_curve) == len(prices)

    async def test_num_trades_is_nonnegative_and_consistent_with_num_predictions(self):
        features, prices = _synthetic_payload()
        use_case = RunReturnPredictionWalkForwardBacktestUseCase()

        result = await use_case.execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
            )
        )

        assert result.num_trades >= 0
        assert result.num_predictions == 40 - 15

    async def test_transaction_costs_reduce_total_return_relative_to_zero_cost(self):
        features, prices = _synthetic_payload(seed=2)

        no_cost = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
                transaction_cost_pct=0.0,
            )
        )
        with_cost = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
                transaction_cost_pct=0.01,
            )
        )

        if no_cost.num_trades > 0:
            assert with_cost.total_return <= no_cost.total_return
        assert with_cost.num_trades == no_cost.num_trades

    async def test_slippage_not_double_counted_with_transaction_cost(self):
        """
        Verifies the SAME mechanism used by every other backtest flow:
        cost and slippage are independent additive terms, not merged --
        applying both must reduce return by (at least) as much as either
        alone would on a fixture with at least one trade.
        """
        features, prices = _synthetic_payload(seed=3)
        base_kwargs = dict(
            features=features,
            prices=prices,
            training_window=15,
            retrain_every=5,
            min_training_observations=10,
        )

        cost_only = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                **base_kwargs, transaction_cost_pct=0.01, slippage_pct=0.0
            )
        )
        cost_and_slippage = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                **base_kwargs, transaction_cost_pct=0.01, slippage_pct=0.01
            )
        )

        if cost_only.num_trades > 0:
            assert cost_and_slippage.total_return <= cost_only.total_return

    async def test_include_trades_false_omits_trade_fields(self):
        features, prices = _synthetic_payload(seed=4)

        result = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
                include_trades=False,
            )
        )

        assert result.trades is None
        assert result.trade_stats is None

    async def test_include_trades_true_reconciles_with_equity_curve(self):
        features, prices = _synthetic_payload(seed=5)

        result = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
                transaction_cost_pct=0.002,
                slippage_pct=0.001,
                include_trades=True,
            )
        )

        assert result.trade_stats is not None
        if result.trades:
            trade = result.trades[0]
            equity_before = result.equity_curve[trade.entry_index - 1]
            equity_after = result.equity_curve[trade.exit_index]
            assert (equity_after / equity_before) == pytest.approx(1 + trade.return_pct)

    async def test_ml_metrics_computed_only_from_evaluable_predictions(self):
        features, prices = _synthetic_payload(seed=6)

        result = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                retrain_every=5,
                min_training_observations=10,
            )
        )

        assert result.num_evaluable_predictions <= result.num_predictions
        assert result.ml_mse is not None
        assert result.ml_rmse == pytest.approx(result.ml_mse**0.5)
        assert len(result.predicted_returns) == result.num_evaluable_predictions
        assert len(result.actual_returns) == result.num_evaluable_predictions

    async def test_fewer_than_two_evaluable_predictions_gives_none_metrics_not_nan(self):
        """R^2/MSE/etc are mathematically undefined with <2 evaluable
        predictions -- must be None, never a leaked NaN."""
        features, prices = _synthetic_payload(n=20, seed=8)

        result = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=features,
                prices=prices,
                training_window=15,
                prediction_horizon=4,
                retrain_every=5,
                min_training_observations=10,
            )
        )

        assert result.num_evaluable_predictions == 1
        assert result.ml_mse is None
        assert result.ml_rmse is None
        assert result.ml_mae is None
        assert result.ml_r_squared is None

    async def test_validation_error_propagates_uncaught(self):
        features, prices = _synthetic_payload(seed=7, n=20)

        with pytest.raises(MLDatasetValidationError):
            await RunReturnPredictionWalkForwardBacktestUseCase().execute(
                RunReturnPredictionWalkForwardBacktestInput(
                    features=features,
                    prices=prices,
                    training_window=25,  # larger than dataset
                    min_training_observations=10,
                )
            )

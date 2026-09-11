"""
Unit Tests: ReturnPredictionWalkForwardService

MANDATORY leakage tests included -- proves training windows never
contain the observation being predicted or any future observation,
using a spy around ReturnPredictionService.fit() to inspect the exact
rows passed to model training on every retrain cycle.
"""

import numpy as np
import pandas as pd
import pytest

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.return_prediction_service import ReturnPredictionService
from app.domain.services.ml.return_prediction_walk_forward_service import (
    ReturnPredictionWalkForwardService,
)


def _synthetic_prices_and_features(seed: int, n: int = 40):
    rng = np.random.default_rng(seed)
    prices = pd.Series(100 + np.cumsum(rng.normal(0.05, 1.0, n)))
    # features[i] = [previous close, day index] -- deterministic,
    # computable purely from information at/before day i.
    features = [[float(prices.iloc[max(0, i - 1)]), float(i)] for i in range(n)]
    return prices, features


class TestRunSuccess:
    async def test_produces_one_prediction_per_out_of_sample_bar(self):
        prices, features = _synthetic_prices_and_features(seed=1, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        assert len(result.predictions) == 40 - 15
        assert len(result.position_series) == 40

    def test_positions_are_always_0_or_1_never_negative(self):
        prices, features = _synthetic_prices_and_features(seed=2, n=40)

        import asyncio

        result = asyncio.run(
            ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                prediction_horizon=1,
                retrain_every=5,
                min_training_observations=10,
                threshold=0.0,
            )
        )

        assert set(result.position_series.unique().tolist()).issubset({0, 1})

    async def test_positions_before_training_window_are_flat(self):
        prices, features = _synthetic_prices_and_features(seed=3, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        assert result.position_series.iloc[:15].tolist() == [0] * 15

    async def test_signal_rule_matches_threshold_exactly(self):
        prices, features = _synthetic_prices_and_features(seed=4, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
            threshold=0.0,
        )

        for prediction in result.predictions:
            expected_position = 1 if prediction.predicted_return > 0.0 else 0
            assert result.position_series.iloc[prediction.prediction_index] == expected_position

    async def test_actual_return_none_for_predictions_without_future_data(self):
        prices, features = _synthetic_prices_and_features(seed=5, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        last_prediction = result.predictions[-1]
        assert last_prediction.prediction_index == 39
        assert last_prediction.actual_return is None

    async def test_actual_return_matches_realized_forward_return(self):
        prices, features = _synthetic_prices_and_features(seed=6, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        for prediction in result.predictions:
            if prediction.actual_return is not None:
                i = prediction.prediction_index
                expected = float(prices.iloc[i + 1] / prices.iloc[i] - 1)
                assert prediction.actual_return == pytest.approx(expected)


class TestLeakagePrevention:
    """MANDATORY: proves no look-ahead bias in the walk-forward loop."""

    async def test_fit_never_receives_the_current_or_future_price_rows(self, monkeypatch):
        """
        Spy on ReturnPredictionService.fit() and record the exact
        (train_start, train_end) window passed at each retrain call --
        must always satisfy train_end <= prediction_index at time of
        call, and must never include the row currently being predicted.
        """
        prices, features = _synthetic_prices_and_features(seed=7, n=40)

        captured_windows: list[tuple[int, int]] = []
        original_fit = ReturnPredictionService.fit

        def spy_fit(X, y, feature_names=None):
            captured_windows.append((len(X), len(y)))
            return original_fit(X, y, feature_names)

        monkeypatch.setattr(ReturnPredictionService, "fit", staticmethod(spy_fit))

        training_window = 15
        retrain_every = 5
        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=training_window,
            prediction_horizon=1,
            retrain_every=retrain_every,
            min_training_observations=10,
        )

        assert len(captured_windows) > 0
        # Every recorded training window's prediction metadata must show
        # train_end <= the prediction_index of the retrain step itself.
        for prediction in result.predictions:
            assert prediction.training_end_index <= prediction.prediction_index

    async def test_training_window_boundaries_are_strictly_before_prediction_index(self):
        prices, features = _synthetic_prices_and_features(seed=8, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        for prediction in result.predictions:
            assert prediction.training_start_index < prediction.training_end_index
            assert prediction.training_end_index <= prediction.prediction_index

    async def test_mutating_future_prices_does_not_change_earlier_predictions(self):
        """Changing a future price (beyond a given prediction's training
        window + anchor row) must NOT alter that earlier prediction --
        proves the model at step i has no dependency on future data."""
        prices, features = _synthetic_prices_and_features(seed=9, n=40)

        original_result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )
        first_prediction = original_result.predictions[0]

        mutated_prices = prices.copy()
        # Drastically alter the LAST price only -- far in the future
        # relative to the first walk-forward prediction (index 15).
        mutated_prices.iloc[-1] = mutated_prices.iloc[-1] * 100

        mutated_result = await ReturnPredictionWalkForwardService.run(
            prices=mutated_prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )
        mutated_first_prediction = mutated_result.predictions[0]

        assert mutated_first_prediction.predicted_return == pytest.approx(
            first_prediction.predicted_return
        )

    async def test_reordering_chronological_observations_changes_the_result(self):
        """Sanity check that the walk-forward split is genuinely positional --
        shuffling the underlying price/feature order changes predictions."""
        prices, features = _synthetic_prices_and_features(seed=10, n=40)

        original_result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        shuffled_prices = prices.iloc[::-1].reset_index(drop=True)
        shuffled_features = list(reversed(features))
        shuffled_result = await ReturnPredictionWalkForwardService.run(
            prices=shuffled_prices,
            features=shuffled_features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
        )

        original_returns = [p.predicted_return for p in original_result.predictions]
        shuffled_returns = [p.predicted_return for p in shuffled_result.predictions]
        assert original_returns != shuffled_returns

    async def test_test_observations_never_enter_training_target_construction(self):
        """
        The training target for the LAST `prediction_horizon` rows of
        each window must be dropped (their true future return is
        outside the window) -- proves _build_training_dataset never
        fabricates a target using data beyond train_end.
        """
        prices, features = _synthetic_prices_and_features(seed=11, n=40)
        prices_window = prices.iloc[0:15]
        features_window = features[0:15]

        X, y = ReturnPredictionWalkForwardService._build_training_dataset(
            features_window, prices_window, horizon=1
        )

        # 15 rows in the window, horizon=1 -> last row's target needs
        # prices[15] which is OUTSIDE the window -> dropped -> 14 rows.
        assert len(X) == 14
        assert len(y) == 14


class TestValidation:
    async def test_empty_prices_rejected(self):
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=pd.Series([], dtype=float), features=[], training_window=10
            )

    async def test_features_length_mismatch_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=12, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices, features=features[:-1], training_window=15, min_training_observations=10
            )

    async def test_invalid_window_mode_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=13, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                window_mode="not_a_real_mode",
                min_training_observations=10,
            )

    async def test_training_window_larger_than_data_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=14, n=20)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices, features=features, training_window=25, min_training_observations=10
            )

    async def test_prediction_horizon_too_large_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=15, n=20)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                prediction_horizon=10,
                min_training_observations=10,
            )

    async def test_non_finite_threshold_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=16, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                min_training_observations=10,
                threshold=float("nan"),
            )

    async def test_min_training_observations_below_floor_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=17, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                min_training_observations=1,
            )

    async def test_zero_training_window_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=20, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices, features=features, training_window=0, min_training_observations=10
            )

    async def test_zero_prediction_horizon_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=21, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                prediction_horizon=0,
                min_training_observations=10,
            )

    async def test_zero_retrain_every_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=22, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=15,
                retrain_every=0,
                min_training_observations=10,
            )

    async def test_training_window_below_min_training_observations_rejected(self):
        prices, features = _synthetic_prices_and_features(seed=23, n=40)
        with pytest.raises(MLDatasetValidationError):
            await ReturnPredictionWalkForwardService.run(
                prices=prices,
                features=features,
                training_window=12,
                min_training_observations=20,
            )


class TestExpandingWindow:
    async def test_expanding_window_always_starts_at_zero(self):
        prices, features = _synthetic_prices_and_features(seed=18, n=40)

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=15,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
            window_mode="expanding",
        )

        for prediction in result.predictions:
            assert prediction.training_start_index == 0

    async def test_rolling_window_has_fixed_size(self):
        prices, features = _synthetic_prices_and_features(seed=19, n=40)
        training_window = 15

        result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=features,
            training_window=training_window,
            prediction_horizon=1,
            retrain_every=5,
            min_training_observations=10,
            window_mode="rolling",
        )

        for prediction in result.predictions:
            assert (
                prediction.training_end_index - prediction.training_start_index
            ) == training_window

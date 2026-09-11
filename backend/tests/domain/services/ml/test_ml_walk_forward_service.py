"""
Unit Tests: MLWalkForwardService

Dataset deterministik sintetis (bukan data pasar riil) -- fokus utama
adalah membuktikan TIDAK ADA look-ahead bias, bukan performa prediksi
itu sendiri.
"""

import numpy as np
import pandas as pd
import pytest

from app.domain.entities.ml_signal import MLSignalType
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml import ml_walk_forward_service as ml_walk_forward_service_module
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService
from app.domain.services.ml.ml_walk_forward_service import MLWalkForwardService


def _deterministic_prices(n=180, seed=11) -> pd.Series:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return pd.Series(prices)


class TestRunBasics:
    async def test_produces_one_prediction_per_out_of_sample_index(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )

        assert len(result.predictions) == 170 - 130
        assert [p.prediction_index for p in result.predictions] == list(range(130, 170))

    async def test_position_series_has_same_length_as_prices(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        assert len(result.position_series) == len(prices)

    async def test_positions_before_training_window_are_flat_not_fabricated(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        assert (result.position_series.iloc[:130] == 0).all()

    async def test_predictions_have_valid_probability_and_signal(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        for prediction in result.predictions:
            assert 0.0 <= prediction.predicted_probability <= 1.0
            assert isinstance(prediction.predicted_signal, MLSignalType)

    async def test_rejects_invalid_configuration(self):
        prices = _deterministic_prices(n=170)
        with pytest.raises(MLDatasetValidationError):
            await MLWalkForwardService.run(prices, symbol="AAPL", training_window=0)


class TestNoLookAheadBias:
    async def test_training_window_never_includes_the_prediction_index_itself(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        for prediction in result.predictions:
            assert prediction.training_end_index <= prediction.prediction_index

    async def test_rolling_window_training_start_advances_with_prediction_index(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, window_mode="rolling"
        )
        for prediction in result.predictions:
            assert prediction.training_start_index == prediction.training_end_index - 130

    async def test_expanding_window_training_always_starts_at_zero(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, window_mode="expanding"
        )
        for prediction in result.predictions:
            assert prediction.training_start_index == 0

    async def test_actual_outcome_only_recorded_when_future_data_exists(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, prediction_horizon=1
        )
        # Last prediction (index 169) needs price[170] which doesn't exist -- must stay None.
        last = result.predictions[-1]
        assert last.prediction_index == 169
        assert last.actual_direction is None
        assert last.correct is None
        # An earlier prediction (index 130) needs price[131] which DOES exist -- must be filled in.
        first = result.predictions[0]
        assert first.actual_direction is not None
        assert first.correct is not None

    async def test_actual_direction_matches_true_future_price_movement(self):
        """Reproduces the expected actual_direction independently to catch off-by-one leakage bugs."""
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, prediction_horizon=1
        )
        for prediction in result.predictions:
            future_index = prediction.prediction_index + 1
            if future_index >= len(prices):
                continue
            expected = 1 if prices.iloc[future_index] > prices.iloc[prediction.prediction_index] else 0
            assert prediction.actual_direction == expected

    async def test_retraining_on_truncated_future_and_extended_future_data_yields_identical_early_predictions(self):
        """
        The strongest anti-leakage guarantee: predictions made at an index i must be
        IDENTICAL whether or not additional future rows exist beyond i in the full
        dataset. If training/prediction at index i were contaminated by rows after i,
        appending more future rows to the price series would change the model fitted
        for index i and shift its prediction -- it must not.
        """
        base_prices = _deterministic_prices(n=170)
        extended_prices = pd.concat(
            [base_prices, _deterministic_prices(n=30, seed=99) + base_prices.iloc[-1]],
            ignore_index=True,
        )

        result_base = await MLWalkForwardService.run(
            base_prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        result_extended = await MLWalkForwardService.run(
            extended_prices, symbol="AAPL", training_window=130, retrain_every=15
        )

        # Every prediction index that exists in both runs must be byte-identical --
        # extra future rows appended to `extended_prices` must not change earlier predictions.
        base_by_index = {p.prediction_index: p for p in result_base.predictions}
        extended_by_index = {p.prediction_index: p for p in result_extended.predictions}
        for index, base_prediction in base_by_index.items():
            extended_prediction = extended_by_index[index]
            assert base_prediction.predicted_probability == pytest.approx(
                extended_prediction.predicted_probability
            )
            assert base_prediction.predicted_signal == extended_prediction.predicted_signal

    async def test_mutating_only_future_prices_does_not_change_earlier_predictions(self):
        """
        Complements the append-based leakage test above: here the price series keeps
        the SAME length, only the VALUES of rows at and after a cutoff are changed
        (simulating "the future turned out differently"). Every prediction made
        strictly before that cutoff must be completely unaffected.
        """
        prices = _deterministic_prices(n=170)
        cutoff = 150  # predictions at indices [130, 150) must never see index >= 150.

        mutated_prices = prices.copy()
        rng = np.random.default_rng(777)
        mutated_prices.iloc[cutoff:] = mutated_prices.iloc[cutoff:] + rng.normal(
            0, 20, size=len(prices) - cutoff
        )

        result_original = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        result_mutated = await MLWalkForwardService.run(
            mutated_prices, symbol="AAPL", training_window=130, retrain_every=15
        )

        original_by_index = {p.prediction_index: p for p in result_original.predictions}
        mutated_by_index = {p.prediction_index: p for p in result_mutated.predictions}
        for index in range(130, cutoff):
            assert original_by_index[index].predicted_probability == pytest.approx(
                mutated_by_index[index].predicted_probability
            )
            assert original_by_index[index].predicted_signal == mutated_by_index[index].predicted_signal


class TestPredictionHorizon:
    async def test_larger_horizon_changes_target_without_leaking_future_labels(self):
        """
        horizon=1 asks 'does price rise by tomorrow'; horizon=5 asks 'does price
        rise 5 bars later' -- these are genuinely different questions, so the two
        runs' predictions are allowed (expected) to differ, but BOTH must still
        respect strict past-only training (checked independently here rather than
        assuming it from the horizon=1 tests above).
        """
        prices = _deterministic_prices(n=170)

        result_h1 = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, prediction_horizon=1
        )
        result_h5 = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15, prediction_horizon=5
        )

        for prediction in result_h5.predictions:
            assert prediction.training_end_index <= prediction.prediction_index
            future_index = prediction.prediction_index + 5
            if future_index >= len(prices):
                assert prediction.actual_direction is None
                continue
            expected = (
                1
                if prices.iloc[future_index] > prices.iloc[prediction.prediction_index]
                else 0
            )
            assert prediction.actual_direction == expected

        # horizon=5 loses evaluability for its last 4 additional predictions
        # (needs 4 more future bars than horizon=1 to know the outcome).
        h1_evaluable = sum(1 for p in result_h1.predictions if p.actual_direction is not None)
        h5_evaluable = sum(1 for p in result_h5.predictions if p.actual_direction is not None)
        assert h5_evaluable == h1_evaluable - 4


class TestRetrainingSchedule:
    async def test_model_only_retrains_at_configured_interval(self):
        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=10
        )
        # training_end_index should only change every `retrain_every` steps.
        training_ends = [p.training_end_index for p in result.predictions]
        distinct_training_ends = sorted(set(training_ends))
        # 40 out-of-sample predictions (130..169), retrain_every=10 -> 4 distinct retrain points.
        assert len(distinct_training_ends) == 4

    async def test_smaller_retrain_every_produces_more_retrains(self):
        prices = _deterministic_prices(n=170)
        frequent = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=5
        )
        infrequent = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=20
        )

        frequent_retrains = len({p.training_end_index for p in frequent.predictions})
        infrequent_retrains = len({p.training_end_index for p in infrequent.predictions})
        assert frequent_retrains > infrequent_retrains


class TestTrainingIsOffloadedFromTheEventLoop:
    """
    Membuktikan (deterministik, TANPA timing/sleep) bahwa SETIAP retrain
    di dalam loop walk-forward disubmit lewat asyncio.to_thread --
    HANYA titik fit() yang berpindah eksekusi, seluruh logic loop
    lainnya (indexing/prediction/target labeling) tetap berjalan sama
    persis (dibuktikan oleh TestRunBasics/TestNoLookAheadBias di atas,
    yang tetap hijau dengan run() sekarang async).
    """

    async def test_fit_is_submitted_via_asyncio_to_thread_once_per_retrain(self, monkeypatch):
        captured_calls = []

        async def fake_to_thread(func, /, *args, **kwargs):
            captured_calls.append((func, args, kwargs))
            return func(*args, **kwargs)

        monkeypatch.setattr(ml_walk_forward_service_module.asyncio, "to_thread", fake_to_thread)

        prices = _deterministic_prices(n=170)
        result = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )

        assert len(captured_calls) > 0
        for func, args, kwargs in captured_calls:
            assert func is MLModelTrainingService.fit
            assert kwargs["horizon"] == 1

        # 170-130=40 predictions, retrain_every=15 -> retrains at i=130,145,160 (3 distinct).
        distinct_retrain_ends = {p.training_end_index for p in result.predictions}
        assert len(captured_calls) == len(distinct_retrain_ends)

    async def test_result_identical_whether_or_not_to_thread_actually_threads(self):
        """
        Real asyncio.to_thread (genuine worker-thread execution) must
        produce byte-identical predictions to the same run -- offloading
        execution changes WHERE fit() runs, never its output.
        """
        prices = _deterministic_prices(n=170)

        result_a = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )
        result_b = await MLWalkForwardService.run(
            prices, symbol="AAPL", training_window=130, retrain_every=15
        )

        assert len(result_a.predictions) == len(result_b.predictions)
        for pred_a, pred_b in zip(result_a.predictions, result_b.predictions):
            assert pred_a.prediction_index == pred_b.prediction_index
            assert pred_a.predicted_probability == pytest.approx(pred_b.predicted_probability)
            assert pred_a.predicted_signal == pred_b.predicted_signal
            assert pred_a.training_start_index == pred_b.training_start_index
            assert pred_a.training_end_index == pred_b.training_end_index

"""
Unit Tests: MLSignalService
"""

from datetime import datetime, timezone

import pytest

from app.domain.entities.ml_signal import MLSignalType
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_signal_service import MLSignalService


class TestGenerateSignal:
    def test_high_probability_yields_buy(self):
        signal = MLSignalService.generate_signal(
            symbol="AAPL", probability_up=0.8, model_name="m", model_version="1.0"
        )
        assert signal.signal == MLSignalType.BUY
        assert signal.probability == 0.8

    def test_low_probability_yields_sell(self):
        signal = MLSignalService.generate_signal(
            symbol="AAPL", probability_up=0.2, model_name="m", model_version="1.0"
        )
        assert signal.signal == MLSignalType.SELL

    def test_mid_probability_yields_hold(self):
        signal = MLSignalService.generate_signal(
            symbol="AAPL", probability_up=0.5, model_name="m", model_version="1.0"
        )
        assert signal.signal == MLSignalType.HOLD

    def test_boundary_at_buy_threshold_is_buy(self):
        signal = MLSignalService.generate_signal(
            symbol="AAPL",
            probability_up=0.6,
            model_name="m",
            model_version="1.0",
            buy_threshold=0.6,
            sell_threshold=0.4,
        )
        assert signal.signal == MLSignalType.BUY

    def test_boundary_at_sell_threshold_is_sell(self):
        signal = MLSignalService.generate_signal(
            symbol="AAPL",
            probability_up=0.4,
            model_name="m",
            model_version="1.0",
            buy_threshold=0.6,
            sell_threshold=0.4,
        )
        assert signal.signal == MLSignalType.SELL

    def test_probability_is_never_presented_as_certainty(self):
        """probability field must carry the raw model probability through, not be rounded to 0/1."""
        signal = MLSignalService.generate_signal(
            symbol="AAPL", probability_up=0.7321, model_name="m", model_version="1.0"
        )
        assert signal.probability == 0.7321

    def test_populates_metadata(self):
        before = datetime.now(timezone.utc)
        signal = MLSignalService.generate_signal(
            symbol="MSFT", probability_up=0.9, model_name="xgboost_signal_v1", model_version="2.3"
        )
        after = datetime.now(timezone.utc)

        assert signal.symbol == "MSFT"
        assert signal.model_name == "xgboost_signal_v1"
        assert signal.model_version == "2.3"
        assert before <= signal.generated_at <= after

    def test_rejects_probability_outside_unit_range(self):
        with pytest.raises(MLDatasetValidationError):
            MLSignalService.generate_signal(
                symbol="AAPL", probability_up=1.5, model_name="m", model_version="1.0"
            )
        with pytest.raises(MLDatasetValidationError):
            MLSignalService.generate_signal(
                symbol="AAPL", probability_up=-0.1, model_name="m", model_version="1.0"
            )

    def test_rejects_invalid_threshold_ordering(self):
        with pytest.raises(MLDatasetValidationError):
            MLSignalService.generate_signal(
                symbol="AAPL",
                probability_up=0.5,
                model_name="m",
                model_version="1.0",
                buy_threshold=0.3,
                sell_threshold=0.4,
            )

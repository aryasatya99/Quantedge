"""
Unit Tests: FactorModelService
"""

import pytest

from app.domain.entities.factor_model import FACTOR_CATALOG, FactorId, FactorStatus
from app.domain.exceptions.domain_exceptions import FactorValidationError
from app.domain.services.factor_model_service import FactorModelService


class TestListAvailableFactors:
    def test_returns_full_catalog(self):
        result = FactorModelService.list_available_factors()

        assert len(result) == len(FACTOR_CATALOG)
        assert {f.factor_id for f in result} == set(FactorId)


class TestValidateRequestedFactors:
    def test_empty_list_is_rejected(self):
        with pytest.raises(FactorValidationError):
            FactorModelService.validate_requested_factors([])

    def test_valid_factors_pass(self):
        FactorModelService.validate_requested_factors([FactorId.MARKET, FactorId.SIZE])

    def test_too_many_factors_is_rejected(self):
        with pytest.raises(FactorValidationError):
            FactorModelService.validate_requested_factors(list(FactorId) + [FactorId.MARKET])


class TestAnalyzeWithSufficientData:
    def test_available_factor_has_exposure_and_contribution(self):
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]

        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET],
            asset_returns=asset_returns,
            factor_returns={FactorId.MARKET: market_returns},
        )

        assert len(results) == 1
        assert results[0].status == FactorStatus.AVAILABLE
        assert results[0].exposure is not None
        assert results[0].contribution is not None
        assert results[0].reason is None

    def test_multiple_factors_are_all_analyzed(self):
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]
        size_returns = [0.002, -0.001, 0.003, -0.002, 0.001, 0.0, 0.002, -0.001, 0.001, 0.0]

        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET, FactorId.SIZE],
            asset_returns=asset_returns,
            factor_returns={FactorId.MARKET: market_returns, FactorId.SIZE: size_returns},
        )

        assert len(results) == 2
        assert {r.factor_id for r in results} == {FactorId.MARKET, FactorId.SIZE}

    def test_result_is_deterministic(self):
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]

        first = FactorModelService.analyze(
            [FactorId.MARKET], asset_returns, {FactorId.MARKET: market_returns}
        )
        second = FactorModelService.analyze(
            [FactorId.MARKET], asset_returns, {FactorId.MARKET: market_returns}
        )

        assert first[0].exposure == second[0].exposure
        assert first[0].contribution == second[0].contribution


class TestAnalyzeWithMissingData:
    def test_missing_asset_returns_marks_all_factors_unavailable(self):
        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET, FactorId.MOMENTUM],
            asset_returns=None,
            factor_returns=None,
        )

        assert all(r.status == FactorStatus.UNAVAILABLE for r in results)
        assert all(r.exposure is None and r.contribution is None for r in results)
        assert all(r.reason for r in results)

    def test_missing_factor_returns_marks_that_factor_unavailable(self):
        asset_returns = [0.01, 0.02, -0.01, 0.03]

        results = FactorModelService.analyze(
            factor_ids=[FactorId.MOMENTUM],
            asset_returns=asset_returns,
            factor_returns={},
        )

        assert results[0].status == FactorStatus.UNAVAILABLE
        assert "not provided" in results[0].reason or "not stored" in results[0].reason

    def test_mismatched_length_marks_unavailable(self):
        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET],
            asset_returns=[0.01, 0.02, 0.03],
            factor_returns={FactorId.MARKET: [0.01, 0.02]},
        )

        assert results[0].status == FactorStatus.UNAVAILABLE

    def test_insufficient_data_points_marks_unavailable(self):
        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET],
            asset_returns=[0.01],
            factor_returns={FactorId.MARKET: [0.01]},
        )

        assert results[0].status == FactorStatus.UNAVAILABLE

    def test_partial_availability_mixed_factors(self):
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]

        results = FactorModelService.analyze(
            factor_ids=[FactorId.MARKET, FactorId.QUALITY],
            asset_returns=asset_returns,
            factor_returns={FactorId.MARKET: market_returns},
        )

        market_result = next(r for r in results if r.factor_id == FactorId.MARKET)
        quality_result = next(r for r in results if r.factor_id == FactorId.QUALITY)
        assert market_result.status == FactorStatus.AVAILABLE
        assert quality_result.status == FactorStatus.UNAVAILABLE


class TestInvalidFactorRequest:
    def test_unknown_factor_raises_validation_error(self):
        with pytest.raises(FactorValidationError):
            FactorModelService.analyze(
                factor_ids=["NOT_A_REAL_FACTOR"],
                asset_returns=[0.01, 0.02],
                factor_returns=None,
            )

    def test_empty_factor_list_raises_validation_error(self):
        with pytest.raises(FactorValidationError):
            FactorModelService.analyze(factor_ids=[], asset_returns=None, factor_returns=None)

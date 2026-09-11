"""
Unit Tests: RunBlackLittermanUseCase
"""

import numpy as np
import pytest

from app.application.dto.portfolio_theory_dto import BlackLittermanViewInput, RunBlackLittermanInput
from app.application.use_cases.run_black_litterman import RunBlackLittermanUseCase
from app.domain.exceptions.domain_exceptions import InvalidPortfolioError


def _returns(seed: int, n: int, means: list[float], stds: list[float]) -> list[list[float]]:
    rng = np.random.default_rng(seed)
    return np.column_stack([rng.normal(m, s, n) for m, s in zip(means, stds)]).tolist()


_RETURNS = _returns(3, 120, [0.0008, 0.0006, 0.0010], [0.010, 0.011, 0.018])


class TestRunBlackLittermanUseCase:
    def test_max_sharpe_integration_produces_valid_portfolio(self):
        use_case = RunBlackLittermanUseCase()

        result = use_case.execute(
            RunBlackLittermanInput(
                symbols=["A", "B", "C"],
                returns_matrix=_RETURNS,
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanViewInput(symbol="A", view_return=0.15, confidence=0.8)],
                optimization_type="max_sharpe",
            )
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(w >= -1e-6 for w in result.weights)
        assert all(np.isfinite(w) for w in result.weights)
        assert np.isfinite(result.expected_return)
        assert np.isfinite(result.volatility)
        assert np.isfinite(result.sharpe_ratio)
        assert len(result.equilibrium_returns) == 3
        assert len(result.posterior_returns) == 3

    def test_min_variance_integration_produces_valid_portfolio(self):
        use_case = RunBlackLittermanUseCase()

        result = use_case.execute(
            RunBlackLittermanInput(
                symbols=["A", "B", "C"],
                returns_matrix=_RETURNS,
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[],
                optimization_type="min_variance",
            )
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(w >= -1e-6 for w in result.weights)

    def test_no_views_posterior_equals_equilibrium(self):
        use_case = RunBlackLittermanUseCase()

        result = use_case.execute(
            RunBlackLittermanInput(
                symbols=["A", "B", "C"],
                returns_matrix=_RETURNS,
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[],
            )
        )

        assert result.posterior_returns == pytest.approx(result.equilibrium_returns)

    def test_risk_parity_optimization_type_rejected(self):
        """risk_parity does not consume expected returns -- combining it with
        Black-Litterman is mathematically meaningless, must be rejected explicitly."""
        use_case = RunBlackLittermanUseCase()

        with pytest.raises(InvalidPortfolioError):
            use_case.execute(
                RunBlackLittermanInput(
                    symbols=["A", "B", "C"],
                    returns_matrix=_RETURNS,
                    equilibrium_weights=[0.5, 0.3, 0.2],
                    views=[],
                    optimization_type="risk_parity",
                )
            )

    def test_invalid_equilibrium_weights_propagates_from_domain_service(self):
        use_case = RunBlackLittermanUseCase()

        with pytest.raises(InvalidPortfolioError):
            use_case.execute(
                RunBlackLittermanInput(
                    symbols=["A", "B", "C"],
                    returns_matrix=_RETURNS,
                    equilibrium_weights=[0.5, 0.5, 0.5],
                    views=[],
                )
            )

    def test_view_result_echoed_back_in_output(self):
        use_case = RunBlackLittermanUseCase()
        views = [BlackLittermanViewInput(symbol="B", view_return=0.05, confidence=0.6)]

        result = use_case.execute(
            RunBlackLittermanInput(
                symbols=["A", "B", "C"],
                returns_matrix=_RETURNS,
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=views,
            )
        )

        assert result.views == views
        assert result.risk_aversion == 2.5
        assert result.tau == 0.05

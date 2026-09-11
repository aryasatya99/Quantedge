"""
Use Case: RunBlackLittermanUseCase

Orkestrasi: BlackLittermanService (equilibrium + posterior returns,
SUDAH ADA, TIDAK diubah) -> PortfolioOptimizationService (SUDAH ADA,
TIDAK ADA engine optimasi kedua) dipanggil dengan
`expected_returns_override=posterior_returns` (parameter baru
Milestone 18 di PortfolioOptimizationService) -- posterior returns
Black-Litterman MENGGANTIKAN sample-mean expected returns yang
biasanya dipakai min-variance/max-Sharpe, covariance matrix TETAP
identik (dari returns_matrix yang sama).

`optimization_type` HANYA "min_variance"/"max_sharpe" -- risk_parity
tidak memakai expected returns dalam optimasinya (murni equalize risk
contribution), kombinasi dengan Black-Litterman tidak bermakna secara
matematis (lihat RunBlackLittermanInput docstring).
"""

from app.application.dto.portfolio_theory_dto import RunBlackLittermanInput, RunBlackLittermanOutput
from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.black_litterman_service import BlackLittermanService, BlackLittermanView
from app.domain.services.portfolio_optimization_service import PortfolioOptimizationService

_SUPPORTED_OPTIMIZATION_TYPES = frozenset({"min_variance", "max_sharpe"})


class RunBlackLittermanUseCase:
    """Use case untuk menghitung posterior returns Black-Litterman lalu mengoptimalkan portfolio."""

    def execute(self, input_data: RunBlackLittermanInput) -> RunBlackLittermanOutput:
        if input_data.optimization_type not in _SUPPORTED_OPTIMIZATION_TYPES:
            raise InvalidPortfolioError(
                f"optimization_type={input_data.optimization_type!r} tidak didukung untuk "
                f"Black-Litterman -- pilihan yang tersedia: {sorted(_SUPPORTED_OPTIMIZATION_TYPES)}."
            )

        views = [
            BlackLittermanView(symbol=v.symbol, view_return=v.view_return, confidence=v.confidence)
            for v in input_data.views
        ]

        bl_result = BlackLittermanService.run(
            returns_matrix=input_data.returns_matrix,
            symbols=input_data.symbols,
            equilibrium_weights=input_data.equilibrium_weights,
            views=views,
            risk_aversion=input_data.risk_aversion,
            tau=input_data.tau,
        )

        if input_data.optimization_type == "max_sharpe":
            optimized = PortfolioOptimizationService.maximum_sharpe_portfolio(
                input_data.returns_matrix,
                risk_free_rate=input_data.risk_free_rate,
                expected_returns_override=bl_result.posterior_returns,
            )
        else:
            optimized = PortfolioOptimizationService.minimum_variance_portfolio(
                input_data.returns_matrix,
                expected_returns_override=bl_result.posterior_returns,
            )

        return RunBlackLittermanOutput(
            symbols=input_data.symbols,
            equilibrium_weights=input_data.equilibrium_weights,
            equilibrium_returns=bl_result.equilibrium_returns,
            posterior_returns=bl_result.posterior_returns,
            risk_aversion=input_data.risk_aversion,
            tau=input_data.tau,
            views=input_data.views,
            weights=optimized.weights,
            expected_return=optimized.expected_return,
            volatility=optimized.volatility,
            sharpe_ratio=optimized.sharpe_ratio,
        )

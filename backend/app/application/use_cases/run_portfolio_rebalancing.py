"""
Use Case: RunPortfolioRebalancingUseCase

Engine RAW (dates+returns_matrix SUDAH diresolusi caller) untuk
Portfolio Rebalancing (Milestone 20). TIDAK ADA kalkulasi baru di sini
-- seluruh matematika didelegasikan ke PortfolioRebalancingService yang
SUDAH ADA. `mode`/`frequency` divalidasi/dikonversi ke enum di sini
(mapping string -> enum, error mapping ke InvalidPortfolioError yang
SAMA dipakai domain layer -- otomatis ter-mapping ke HTTP 400 lewat
fallback handler DomainError global, SAMA prinsip dengan use case
Portfolio Theory lain).
"""

from app.application.dto.portfolio_theory_dto import (
    RebalanceEventOutput,
    RunPortfolioRebalancingInput,
    RunPortfolioRebalancingOutput,
)
from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.portfolio_rebalancing_service import (
    PortfolioRebalancingService,
    RebalanceFrequency,
    RebalanceMode,
    RebalancingConfig,
)


class RunPortfolioRebalancingUseCase:
    """Use case untuk menjalankan simulasi rebalancing dari returns_matrix mentah."""

    def execute(self, input_data: RunPortfolioRebalancingInput) -> RunPortfolioRebalancingOutput:
        try:
            mode = RebalanceMode(input_data.mode)
        except ValueError as exc:
            raise InvalidPortfolioError(
                f"mode tidak valid: '{input_data.mode}' -- harus salah satu dari "
                f"{[m.value for m in RebalanceMode]}"
            ) from exc

        frequency = None
        if input_data.frequency is not None:
            try:
                frequency = RebalanceFrequency(input_data.frequency)
            except ValueError as exc:
                raise InvalidPortfolioError(
                    f"frequency tidak valid: '{input_data.frequency}' -- harus salah satu dari "
                    f"{[f.value for f in RebalanceFrequency]}"
                ) from exc

        config = RebalancingConfig(
            mode=mode,
            target_weights=input_data.target_weights,
            frequency=frequency,
            threshold=input_data.threshold,
            initial_weights=input_data.initial_weights,
            commission_rate=input_data.transaction_cost_pct,
            slippage_rate=input_data.slippage_pct,
            spread_cost_rate=input_data.spread_cost_pct,
            fixed_fee=input_data.fixed_fee,
        )

        result = PortfolioRebalancingService.run(
            dates=input_data.dates,
            returns_matrix=input_data.returns_matrix,
            config=config,
            initial_capital=input_data.initial_capital,
        )

        return RunPortfolioRebalancingOutput(
            net_equity_curve=result.net_equity_curve,
            gross_equity_curve=result.gross_equity_curve,
            total_return=result.total_return,
            gross_return=result.gross_return,
            annualized_return=result.annualized_return,
            annualized_volatility=result.annualized_volatility,
            sharpe_ratio=result.sharpe_ratio,
            sortino_ratio=result.sortino_ratio,
            max_drawdown=result.max_drawdown,
            num_rebalances=result.num_rebalances,
            total_turnover=result.total_turnover,
            total_transaction_cost=result.total_transaction_cost,
            events=[
                RebalanceEventOutput(date=e.date, reason=e.reason, turnover=e.turnover, cost=e.cost)
                for e in result.events
            ],
        )

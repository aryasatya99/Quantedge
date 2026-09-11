"""
Use Case: RunBacktestUseCase
"""

import pandas as pd

from app.application.dto.backtest_dto import (
    RunBacktestInput,
    RunBacktestOutput,
    trade_output_from_domain,
)
from app.domain.exceptions.domain_exceptions import InvalidPriceSeriesError
from app.domain.services.backtest_benchmark_comparison_service import (
    BacktestBenchmarkComparisonService,
)
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.services.strategies.moving_average_crossover_strategy import (
    MovingAverageCrossoverStrategy,
)
from app.domain.services.trade_reconstruction_service import TradeReconstructionService


class RunBacktestUseCase:
    """Use case untuk menjalankan backtest strategi Moving Average Crossover."""

    def execute(self, input_data: RunBacktestInput) -> RunBacktestOutput:
        prices = pd.Series(input_data.prices)
        strategy = MovingAverageCrossoverStrategy(
            short_window=input_data.short_window,
            long_window=input_data.long_window,
        )

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=strategy,
            initial_capital=input_data.initial_capital,
            transaction_cost_pct=input_data.transaction_cost_pct,
            slippage_pct=input_data.slippage_pct,
            spread_cost_pct=input_data.spread_cost_pct,
            fixed_fee=input_data.fixed_fee,
        )
        result = state.result

        trades = trade_stats = None
        if input_data.include_trades:
            domain_trades = TradeReconstructionService.reconstruct(
                state.executed_position, state.strategy_returns_after_cost
            )
            trades = [trade_output_from_domain(t) for t in domain_trades]
            trade_stats = TradeReconstructionService.compute_stats(domain_trades)

        benchmark_return = alpha = beta = None
        if input_data.benchmark_prices is not None:
            if len(input_data.benchmark_prices) != len(input_data.prices):
                raise InvalidPriceSeriesError(
                    f"benchmark_prices harus berjumlah titik yang sama dengan prices "
                    f"(prices: {len(input_data.prices)}, benchmark_prices: "
                    f"{len(input_data.benchmark_prices)}) -- endpoint ini tidak punya "
                    "tanggal untuk menyelaraskan panjang yang berbeda."
                )

            strategy_returns = pd.Series(result.equity_curve).pct_change().dropna().tolist()
            benchmark_returns = ReturnSeriesService.simple_returns(input_data.benchmark_prices)
            comparison = BacktestBenchmarkComparisonService.compare(
                strategy_returns=strategy_returns,
                benchmark_returns=benchmark_returns,
                risk_free_rate=input_data.risk_free_rate,
            )
            if comparison is not None:
                benchmark_return = comparison.benchmark_return
                alpha = comparison.alpha
                beta = comparison.beta

        return RunBacktestOutput(
            total_return=result.total_return,
            annualized_return=result.annualized_return,
            annualized_volatility=result.annualized_volatility,
            sharpe_ratio=result.sharpe_ratio,
            sortino_ratio=result.sortino_ratio,
            calmar_ratio=result.calmar_ratio,
            max_drawdown=result.max_drawdown,
            max_drawdown_duration=result.max_drawdown_duration,
            recovery_duration=result.recovery_duration,
            recovery_factor=result.recovery_factor,
            num_trades=result.num_trades,
            win_rate=result.win_rate,
            equity_curve=result.equity_curve,
            gross_return=result.gross_return,
            total_transaction_cost=result.total_transaction_cost,
            benchmark_return=benchmark_return,
            alpha=alpha,
            beta=beta,
            trades=trades,
            trade_stats=trade_stats,
        )

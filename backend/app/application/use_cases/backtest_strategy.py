"""
Use Case: BacktestStrategyUseCase

INI TITIK INTEGRASI Strategy Builder -> Backtesting Engine yang sudah
ada. Tidak ada simulasi/kalkulasi P&L baru di sini -- use case ini
HANYA: (1) memuat StrategyDefinition milik user (dengan cek
ownership), (2) mengadaptasinya menjadi `Strategy` lewat
DynamicStrategy, lalu (3) memanggil BacktestingService.run() yang
SUDAH ADA -- persis fungsi yang sama dipakai
RunBacktestUseCase (Moving Average Crossover). Output-nya pun
memakai bentuk RunBacktestOutput yang sama, bukan format baru.

BENCHMARK COMPARISON (opsional, `benchmark_prices`): SAMA PERSIS
dengan implementasi RunBacktestUseCase (/backtest/run) -- TIDAK ADA
rumus alpha/beta/benchmark_return kedua, seluruhnya didelegasikan ke
BacktestBenchmarkComparisonService yang sudah ada (yang sendiri
mendelegasikan ke CAPMService.analyze()). Validasi panjang array yang
sama, exception yang sama (InvalidPriceSeriesError), dan perilaku
None-kalau-tidak-disuplai yang sama.
"""

import pandas as pd

from app.application.dto.backtest_dto import RunBacktestOutput, trade_output_from_domain
from app.application.dto.strategy_dto import BacktestStrategyInput
from app.domain.exceptions.domain_exceptions import (
    InvalidPriceSeriesError,
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.repositories.strategy_repository import StrategyRepository
from app.domain.services.backtest_benchmark_comparison_service import (
    BacktestBenchmarkComparisonService,
)
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.services.strategies.dynamic_strategy import DynamicStrategy
from app.domain.services.trade_reconstruction_service import TradeReconstructionService


class BacktestStrategyUseCase:
    """Use case untuk menjalankan backtest sebuah StrategyDefinition lewat engine yang sudah ada."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, input_data: BacktestStrategyInput) -> RunBacktestOutput:
        strategy = await self._strategy_repository.find_by_id(input_data.strategy_id)
        if strategy is None:
            raise StrategyNotFoundError(
                f"Strategy dengan id {input_data.strategy_id} tidak ditemukan"
            )
        if strategy.user_id != input_data.user_id:
            raise UnauthorizedStrategyAccessError(
                "Anda tidak memiliki akses untuk menjalankan backtest strategy ini"
            )

        prices = pd.Series(input_data.prices)
        dynamic_strategy = DynamicStrategy(strategy)

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=dynamic_strategy,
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

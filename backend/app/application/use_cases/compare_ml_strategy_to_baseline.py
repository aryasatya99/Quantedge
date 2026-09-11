"""
Use Case: CompareMlStrategyToBaselineUseCase

Membandingkan performa ML return-prediction walk-forward strategy
terhadap baseline Buy & Hold -- KEDUANYA dievaluasi lewat
BacktestingService yang SUDAH ADA, pada data/periode/initial_capital/
transaction_cost_pct/slippage_pct yang SAMA PERSIS. TIDAK ADA engine
backtesting kedua, TIDAK ADA kalkulasi trade/risk/return baru di sini.

ALUR:
1. Sisi ML: memanggil RunReturnPredictionWalkForwardBacktestUseCase
   yang SUDAH ADA APA ADANYA (SATU kali walk-forward + SATU kali
   backtest -- TIDAK diulang di sini) -- mengembalikan seluruh metrik
   trading + kualitas prediksi ML yang sudah lengkap.
2. Sisi baseline: membangun position_series Buy & Hold UNTUK PERIODE
   OUT-OF-SAMPLE YANG SAMA PERSIS dengan ML (flat/0 selama
   training_window, lalu long/1 sampai akhir data -- SAMA PERSIS
   jendela di mana ML walk-forward mulai menghasilkan prediksi,
   lihat ReturnPredictionWalkForwardService) -- position_series ini
   diserahkan ke MLWalkForwardStrategyAdapter yang SUDAH ADA (generic,
   TIDAK diubah/diperluas) lalu BacktestingService.run_with_internal_state()
   yang SUDAH ADA, PERSIS mekanisme yang sama dipakai sisi ML (cost/
   slippage/equity curve/trade count dihitung SAMA PERSIS, TIDAK ADA
   formula kedua).
3. StrategyComparisonService.compare() yang SUDAH ADA menghitung
   selisih -- murni aritmatika, TIDAK ADA metrik baru.

KESETARAAN PERBANDINGAN (fair comparison, lihat brief task §5/§11):
`prices`, `initial_capital`, `transaction_cost_pct`, `slippage_pct`
adalah INPUT YANG SAMA PERSIS dipakai KEDUA sisi (diteruskan apa
adanya ke kedua backtest) -- HANYA sinyal posisi yang berbeda (ML
walk-forward prediction-driven vs baseline always-long-when-active).
Baseline TIDAK memakai leverage/short-selling/dynamic position sizing
apa pun -- exposure penuh (1) persis semantik long-only engine yang
sudah ada, SAMA dengan yang dipakai ML (posisi ML juga selalu 0/1,
lihat ReturnPredictionWalkForwardService -- tidak ada position sizing
di kedua sisi supaya perbandingan apple-to-apple).
"""

import pandas as pd

from app.application.dto.backtest_dto import trade_output_from_domain
from app.application.dto.ml_return_prediction_walk_forward_dto import (
    RunReturnPredictionWalkForwardBacktestInput,
)
from app.application.dto.ml_strategy_comparison_dto import (
    CompareMlStrategyToBaselineInput,
    CompareMlStrategyToBaselineOutput,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest import (
    RunReturnPredictionWalkForwardBacktestUseCase,
)
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.strategies.ml_walk_forward_strategy_adapter import (
    MLWalkForwardStrategyAdapter,
)
from app.domain.services.strategy_comparison_service import (
    ComparableBacktestMetrics,
    StrategyComparisonService,
)
from app.domain.services.trade_reconstruction_service import TradeReconstructionService


class CompareMlStrategyToBaselineUseCase:
    """Use case untuk membandingkan ML walk-forward strategy vs baseline Buy & Hold."""

    async def execute(
        self, input_data: CompareMlStrategyToBaselineInput
    ) -> CompareMlStrategyToBaselineOutput:
        ml_result = await RunReturnPredictionWalkForwardBacktestUseCase().execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=input_data.features,
                prices=input_data.prices,
                training_window=input_data.training_window,
                prediction_horizon=input_data.prediction_horizon,
                retrain_every=input_data.retrain_every,
                min_training_observations=input_data.min_training_observations,
                window_mode=input_data.window_mode,
                threshold=input_data.threshold,
                initial_capital=input_data.initial_capital,
                transaction_cost_pct=input_data.transaction_cost_pct,
                slippage_pct=input_data.slippage_pct,
                feature_names=input_data.feature_names,
                include_trades=input_data.include_trades,
            )
        )

        prices = pd.Series(input_data.prices)
        n = len(prices)
        # Buy & Hold TEPAT untuk periode out-of-sample yang sama dengan
        # ML: flat sebelum training_window (ML juga tidak menghasilkan
        # prediksi/posisi apa pun di sana, lihat
        # ReturnPredictionWalkForwardService.run()), long penuh setelahnya.
        baseline_positions = [0] * min(input_data.training_window, n) + [1] * max(
            0, n - input_data.training_window
        )
        baseline_position_series = pd.Series(baseline_positions, index=prices.index, dtype=int)

        baseline_adapter = MLWalkForwardStrategyAdapter(baseline_position_series)
        baseline_state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=baseline_adapter,
            initial_capital=input_data.initial_capital,
            transaction_cost_pct=input_data.transaction_cost_pct,
            slippage_pct=input_data.slippage_pct,
        )
        baseline_result = baseline_state.result

        comparison = StrategyComparisonService.compare(
            ml_metrics=ComparableBacktestMetrics(
                total_return=ml_result.total_return,
                annualized_return=ml_result.annualized_return,
                annualized_volatility=ml_result.annualized_volatility,
                sharpe_ratio=ml_result.sharpe_ratio,
                max_drawdown=ml_result.max_drawdown,
                num_trades=ml_result.num_trades,
                win_rate=ml_result.win_rate,
            ),
            baseline_metrics=ComparableBacktestMetrics(
                total_return=baseline_result.total_return,
                annualized_return=baseline_result.annualized_return,
                annualized_volatility=baseline_result.annualized_volatility,
                sharpe_ratio=baseline_result.sharpe_ratio,
                max_drawdown=baseline_result.max_drawdown,
                num_trades=baseline_result.num_trades,
                win_rate=baseline_result.win_rate,
            ),
        )

        baseline_trades = baseline_trade_stats = None
        if input_data.include_trades:
            domain_trades = TradeReconstructionService.reconstruct(
                baseline_state.executed_position, baseline_state.strategy_returns_after_cost
            )
            baseline_trades = [trade_output_from_domain(t) for t in domain_trades]
            baseline_trade_stats = TradeReconstructionService.compute_stats(domain_trades)

        return CompareMlStrategyToBaselineOutput(
            ml_total_return=comparison.ml_total_return,
            baseline_total_return=comparison.baseline_total_return,
            return_difference=comparison.return_difference,
            ml_annualized_return=comparison.ml_annualized_return,
            baseline_annualized_return=comparison.baseline_annualized_return,
            ml_volatility=comparison.ml_volatility,
            baseline_volatility=comparison.baseline_volatility,
            volatility_difference=comparison.volatility_difference,
            ml_sharpe_ratio=comparison.ml_sharpe_ratio,
            baseline_sharpe_ratio=comparison.baseline_sharpe_ratio,
            sharpe_difference=comparison.sharpe_difference,
            ml_max_drawdown=comparison.ml_max_drawdown,
            baseline_max_drawdown=comparison.baseline_max_drawdown,
            drawdown_difference=comparison.drawdown_difference,
            ml_num_trades=comparison.ml_num_trades,
            baseline_num_trades=comparison.baseline_num_trades,
            ml_win_rate=comparison.ml_win_rate,
            baseline_win_rate=comparison.baseline_win_rate,
            ml_outperformed=comparison.ml_outperformed,
            ml_mse=ml_result.ml_mse,
            ml_rmse=ml_result.ml_rmse,
            ml_mae=ml_result.ml_mae,
            ml_r_squared=ml_result.ml_r_squared,
            ml_trades=ml_result.trades,
            ml_trade_stats=ml_result.trade_stats,
            baseline_trades=baseline_trades,
            baseline_trade_stats=baseline_trade_stats,
        )

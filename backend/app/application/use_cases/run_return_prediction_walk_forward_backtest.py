"""
Use Case: RunReturnPredictionWalkForwardBacktestUseCase

Titik integrasi ML Return Prediction Walk-Forward <-> BacktestingService
yang SUDAH ADA -- TIDAK ADA engine backtesting/training baru di sini.
Raw-array (BUKAN historical-data-based, lihat DTO docstring): use case
ini HANYA:

1. Menjalankan ReturnPredictionWalkForwardService.run() yang SUDAH ADA
   (retraining periodik + prediksi return kontinu out-of-sample, TANPA
   look-ahead bias).
2. Membangun MLWalkForwardStrategyAdapter (SUDAH ADA, generic -- dipakai
   APA ADANYA, TIDAK diubah) dari position_series hasil walk-forward.
3. Memanggil BacktestingService.run_with_internal_state() yang SUDAH
   ADA -- persis fungsi yang sama dipakai setiap strategi lain di
   aplikasi ini (transaction cost, slippage, equity curve, trade
   count SEPENUHNYA dihitung di sana, TIDAK diduplikasi di sini).
4. Menghitung metrik ML regresi (MSE/RMSE/MAE/R²) HANYA dari prediksi
   yang actual_return-nya sudah diketahui -- TIDAK menghitung ulang
   metrik trading (itu semua dari BacktestingService).
5. Opsional (`include_trades`): merekonstruksi trades lewat
   TradeReconstructionService yang SUDAH ADA (persis pola
   RunBacktestUseCase/BacktestStrategyUseCase), dari state internal
   BacktestingService yang sama -- TIDAK menjalankan backtest kedua.

Kegagalan VALIDASI PARAMETER (training_window tidak valid, features/
prices tidak sama panjang, dst) TIDAK ditangkap di sini -- dibiarkan
lolos sebagai MLDatasetValidationError, dipetakan router ke HTTP 422
(pola yang SAMA dengan POST /ml/train & POST /ml/return-prediction,
BUKAN pola UNAVAILABLE yang khusus untuk kegagalan resolusi data
historis eksternal -- endpoint ini raw-array, tidak ada resolusi
eksternal apa pun).
"""

from math import sqrt

import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.application.dto.backtest_dto import trade_output_from_domain
from app.application.dto.ml_return_prediction_walk_forward_dto import (
    RunReturnPredictionWalkForwardBacktestInput,
    RunReturnPredictionWalkForwardBacktestOutput,
)
from app.domain.entities.return_prediction_walk_forward import (
    ReturnPredictionWalkForwardPrediction,
)
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.ml.return_prediction_walk_forward_service import (
    ReturnPredictionWalkForwardService,
)
from app.domain.services.strategies.ml_walk_forward_strategy_adapter import (
    MLWalkForwardStrategyAdapter,
)
from app.domain.services.trade_reconstruction_service import TradeReconstructionService


class RunReturnPredictionWalkForwardBacktestUseCase:
    """Use case untuk menjalankan ML return-prediction walk-forward + backtest terintegrasi."""

    async def execute(
        self, input_data: RunReturnPredictionWalkForwardBacktestInput
    ) -> RunReturnPredictionWalkForwardBacktestOutput:
        prices = pd.Series(input_data.prices)

        walk_forward_result = await ReturnPredictionWalkForwardService.run(
            prices=prices,
            features=input_data.features,
            training_window=input_data.training_window,
            prediction_horizon=input_data.prediction_horizon,
            retrain_every=input_data.retrain_every,
            min_training_observations=input_data.min_training_observations,
            window_mode=input_data.window_mode,
            threshold=input_data.threshold,
            feature_names=input_data.feature_names,
        )

        adapter = MLWalkForwardStrategyAdapter(walk_forward_result.position_series)
        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=adapter,
            initial_capital=input_data.initial_capital,
            transaction_cost_pct=input_data.transaction_cost_pct,
            slippage_pct=input_data.slippage_pct,
        )
        result = state.result

        ml_metrics = self._compute_ml_metrics(walk_forward_result.predictions)

        trades = trade_stats = None
        if input_data.include_trades:
            domain_trades = TradeReconstructionService.reconstruct(
                state.executed_position, state.strategy_returns_after_cost
            )
            trades = [trade_output_from_domain(t) for t in domain_trades]
            trade_stats = TradeReconstructionService.compute_stats(domain_trades)

        return RunReturnPredictionWalkForwardBacktestOutput(
            training_window=input_data.training_window,
            prediction_horizon=input_data.prediction_horizon,
            retrain_every=input_data.retrain_every,
            window_mode=input_data.window_mode,
            threshold=input_data.threshold,
            num_predictions=len(walk_forward_result.predictions),
            num_evaluable_predictions=ml_metrics["num_evaluable_predictions"],
            predicted_returns=ml_metrics["predicted_returns"],
            actual_returns=ml_metrics["actual_returns"],
            prediction_indices=ml_metrics["prediction_indices"],
            ml_mse=ml_metrics["mse"],
            ml_rmse=ml_metrics["rmse"],
            ml_mae=ml_metrics["mae"],
            ml_r_squared=ml_metrics["r_squared"],
            total_return=result.total_return,
            annualized_return=result.annualized_return,
            annualized_volatility=result.annualized_volatility,
            sharpe_ratio=result.sharpe_ratio,
            max_drawdown=result.max_drawdown,
            num_trades=result.num_trades,
            win_rate=result.win_rate,
            equity_curve=result.equity_curve,
            trades=trades,
            trade_stats=trade_stats,
        )

    @staticmethod
    def _compute_ml_metrics(predictions: list[ReturnPredictionWalkForwardPrediction]) -> dict:
        """
        Menghitung MSE/RMSE/MAE/R² HANYA dari prediksi yang
        actual_return-nya sudah diketahui -- prediksi tanpa outcome
        (titik-titik terakhir dataset) dikecualikan, TIDAK PERNAH
        diberi label palsu supaya bisa ikut dihitung (persis pola
        RunMLWalkForwardBacktestUseCase._compute_ml_metrics untuk
        klasifikasi).
        """
        evaluable = [p for p in predictions if p.actual_return is not None]
        if len(evaluable) < 2:
            # R^2 TIDAK terdefinisi untuk <2 observasi (lihat
            # ReturnPredictionService) -- TIDAK PERNAH membiarkan NaN
            # bocor, None sama seperti kasus classifier untuk metrik
            # yang tidak terdefinisi (mis. ROC-AUC 1 kelas).
            return {
                "num_evaluable_predictions": len(evaluable),
                "predicted_returns": [p.predicted_return for p in evaluable],
                "actual_returns": [p.actual_return for p in evaluable],
                "prediction_indices": [p.prediction_index for p in evaluable],
                "mse": None,
                "rmse": None,
                "mae": None,
                "r_squared": None,
            }

        y_true = [p.actual_return for p in evaluable]
        y_pred = [p.predicted_return for p in evaluable]

        mse = float(mean_squared_error(y_true, y_pred))

        return {
            "num_evaluable_predictions": len(evaluable),
            "predicted_returns": y_pred,
            "actual_returns": y_true,
            "prediction_indices": [p.prediction_index for p in evaluable],
            "mse": mse,
            "rmse": sqrt(mse),
            "mae": float(mean_absolute_error(y_true, y_pred)),
            "r_squared": float(r2_score(y_true, y_pred)),
        }

"""
Use Case: SaveMLWalkForwardRunUseCase

Titik integrasi ML Walk-Forward Backtesting <-> persistence per-user.
TIDAK ADA komputasi walk-forward baru di sini -- use case ini HANYA:

1. Memanggil RunMLWalkForwardBacktestUseCase yang SUDAH ADA (reuse
   penuh -- SATU-SATUNYA tempat walk-forward benar-benar dihitung,
   lihat brief task: "does not duplicate the Backtesting Engine").
2. Membungkus hasilnya menjadi MLWalkForwardRun milik user yang
   sedang login.
3. Menyimpannya lewat MLWalkForwardRunRepository yang SUDAH ADA
   abstraksinya (PostgreSQL di production, in-memory di test).

Run TETAP disimpan meskipun status == UNAVAILABLE (mis. belum ada
vendor historical riil) -- user berhak melihat riwayat percobaan yang
gagal beserta alasannya, bukan hanya yang berhasil.
"""

import uuid
from datetime import datetime, timezone

from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.dto.ml_walk_forward_run_dto import (
    MLWalkForwardRunOutput,
    SaveMLWalkForwardRunInput,
)
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.domain.entities.ml_walk_forward_run import MLWalkForwardRun
from app.domain.repositories.ml_walk_forward_run_repository import MLWalkForwardRunRepository


class SaveMLWalkForwardRunUseCase:
    """Use case untuk menjalankan (via use case yang sudah ada) lalu menyimpan walk-forward run."""

    def __init__(
        self,
        run_backtest_use_case: RunMLWalkForwardBacktestUseCase,
        run_repository: MLWalkForwardRunRepository,
    ) -> None:
        self._run_backtest_use_case = run_backtest_use_case
        self._run_repository = run_repository

    async def execute(self, input_data: SaveMLWalkForwardRunInput) -> MLWalkForwardRunOutput:
        result = await self._run_backtest_use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol=input_data.symbol,
                start_date=input_data.start_date,
                end_date=input_data.end_date,
                training_window=input_data.training_window,
                prediction_horizon=input_data.prediction_horizon,
                retrain_every=input_data.retrain_every,
                min_training_observations=input_data.min_training_observations,
                window_mode=input_data.window_mode,
                buy_threshold=input_data.buy_threshold,
                sell_threshold=input_data.sell_threshold,
                initial_capital=input_data.initial_capital,
                transaction_cost_pct=input_data.transaction_cost_pct,
                model_name=input_data.model_name,
                model_version=input_data.model_version,
            )
        )

        run = MLWalkForwardRun(
            id=uuid.uuid4(),
            user_id=input_data.user_id,
            symbol=result.symbol,
            window_mode=result.window_mode,
            training_window=result.training_window,
            prediction_horizon=result.prediction_horizon,
            retrain_every=result.retrain_every,
            status=result.status,
            reason=result.reason,
            observations_used=result.observations_used,
            num_predictions=result.num_predictions,
            num_evaluable_predictions=result.num_evaluable_predictions,
            ml_accuracy=result.ml_accuracy,
            ml_precision=result.ml_precision,
            ml_recall=result.ml_recall,
            ml_f1_score=result.ml_f1_score,
            ml_roc_auc=result.ml_roc_auc,
            total_return=result.total_return,
            annualized_return=result.annualized_return,
            annualized_volatility=result.annualized_volatility,
            sharpe_ratio=result.sharpe_ratio,
            max_drawdown=result.max_drawdown,
            num_trades=result.num_trades,
            win_rate=result.win_rate,
            equity_curve=result.equity_curve,
            created_at=datetime.now(timezone.utc),
        )
        saved = await self._run_repository.save(run)
        return ml_walk_forward_run_to_output(saved)


def ml_walk_forward_run_to_output(run: MLWalkForwardRun) -> MLWalkForwardRunOutput:
    return MLWalkForwardRunOutput(
        id=run.id,
        symbol=run.symbol,
        window_mode=run.window_mode,
        training_window=run.training_window,
        prediction_horizon=run.prediction_horizon,
        retrain_every=run.retrain_every,
        status=run.status,
        reason=run.reason,
        observations_used=run.observations_used,
        num_predictions=run.num_predictions,
        num_evaluable_predictions=run.num_evaluable_predictions,
        ml_accuracy=run.ml_accuracy,
        ml_precision=run.ml_precision,
        ml_recall=run.ml_recall,
        ml_f1_score=run.ml_f1_score,
        ml_roc_auc=run.ml_roc_auc,
        total_return=run.total_return,
        annualized_return=run.annualized_return,
        annualized_volatility=run.annualized_volatility,
        sharpe_ratio=run.sharpe_ratio,
        max_drawdown=run.max_drawdown,
        num_trades=run.num_trades,
        win_rate=run.win_rate,
        equity_curve=run.equity_curve,
        created_at=run.created_at,
    )

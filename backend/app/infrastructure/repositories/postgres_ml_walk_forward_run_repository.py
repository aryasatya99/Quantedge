"""
Infrastructure Implementation: PostgreSQLMLWalkForwardRunRepository

Implementasi konkret dari MLWalkForwardRunRepository menggunakan
SQLAlchemy async + PostgreSQL, pola yang SAMA dengan
PostgreSQLStrategyRepository. `equity_curve` disimpan sebagai JSONB
(list angka murni), TIDAK PERNAH sebagai objek Python yang di-pickle.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.ml_walk_forward_run import MLWalkForwardRun
from app.domain.repositories.ml_walk_forward_run_repository import MLWalkForwardRunRepository
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.database.models import MLWalkForwardRunModel


class PostgreSQLMLWalkForwardRunRepository(MLWalkForwardRunRepository):
    """Implementasi MLWalkForwardRunRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, run: MLWalkForwardRun) -> MLWalkForwardRun:
        model = self._to_model(run)
        merged_model = await self._session.merge(model)
        await self._session.commit()
        await self._session.refresh(merged_model)
        return self._to_domain(merged_model)

    async def find_by_id(self, run_id: uuid.UUID) -> MLWalkForwardRun | None:
        stmt = select(MLWalkForwardRunModel).where(MLWalkForwardRunModel.id == run_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[MLWalkForwardRun]:
        stmt = (
            select(MLWalkForwardRunModel)
            .where(MLWalkForwardRunModel.user_id == user_id)
            .order_by(MLWalkForwardRunModel.created_at.desc())
        )
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def delete(self, run_id: uuid.UUID) -> None:
        model = await self._session.get(MLWalkForwardRunModel, run_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.commit()

    @staticmethod
    def _to_domain(model: MLWalkForwardRunModel) -> MLWalkForwardRun:
        return MLWalkForwardRun(
            id=model.id,
            user_id=model.user_id,
            symbol=model.symbol,
            window_mode=model.window_mode,
            training_window=model.training_window,
            prediction_horizon=model.prediction_horizon,
            retrain_every=model.retrain_every,
            status=AnalysisAvailability(model.status),
            reason=model.reason,
            observations_used=model.observations_used,
            num_predictions=model.num_predictions,
            num_evaluable_predictions=model.num_evaluable_predictions,
            ml_accuracy=model.ml_accuracy,
            ml_precision=model.ml_precision,
            ml_recall=model.ml_recall,
            ml_f1_score=model.ml_f1_score,
            ml_roc_auc=model.ml_roc_auc,
            total_return=model.total_return,
            annualized_return=model.annualized_return,
            annualized_volatility=model.annualized_volatility,
            sharpe_ratio=model.sharpe_ratio,
            max_drawdown=model.max_drawdown,
            num_trades=model.num_trades,
            win_rate=model.win_rate,
            equity_curve=model.equity_curve,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_model(run: MLWalkForwardRun) -> MLWalkForwardRunModel:
        return MLWalkForwardRunModel(
            id=run.id,
            user_id=run.user_id,
            symbol=run.symbol,
            window_mode=run.window_mode,
            training_window=run.training_window,
            prediction_horizon=run.prediction_horizon,
            retrain_every=run.retrain_every,
            status=run.status.value,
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

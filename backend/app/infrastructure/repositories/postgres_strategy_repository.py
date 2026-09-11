"""
Infrastructure Implementation: PostgreSQLStrategyRepository

Implementasi konkret dari StrategyRepository menggunakan SQLAlchemy
async + PostgreSQL. entry_rule/exit_rule/position_sizing disimpan
sebagai JSONB -- diserialisasi/deserialisasi rekursif antara
ConditionGroup (domain) dan dict (JSON), TIDAK PERNAH sebagai kode yang
dieksekusi.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.strategy_definition import StrategyDefinition
from app.domain.repositories.strategy_repository import StrategyRepository
from app.infrastructure.database.models import StrategyModel
from app.infrastructure.repositories.strategy_json_codec import StrategyJsonCodec


class PostgreSQLStrategyRepository(StrategyRepository):
    """Implementasi StrategyRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, strategy: StrategyDefinition) -> StrategyDefinition:
        model = self._to_model(strategy)
        merged_model = await self._session.merge(model)
        await self._session.commit()
        await self._session.refresh(merged_model)
        return self._to_domain(merged_model)

    async def find_by_id(self, strategy_id: uuid.UUID) -> StrategyDefinition | None:
        stmt = select(StrategyModel).where(StrategyModel.id == strategy_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[StrategyDefinition]:
        stmt = select(StrategyModel).where(StrategyModel.user_id == user_id)
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def delete(self, strategy_id: uuid.UUID) -> None:
        model = await self._session.get(StrategyModel, strategy_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.commit()

    @staticmethod
    def _to_domain(model: StrategyModel) -> StrategyDefinition:
        return StrategyDefinition(
            id=model.id,
            user_id=model.user_id,
            name=model.name,
            description=model.description,
            symbol=model.symbol,
            timeframe=model.timeframe,
            entry_rule=StrategyJsonCodec.group_from_dict(model.entry_rule),
            exit_rule=StrategyJsonCodec.group_from_dict(model.exit_rule),
            position_sizing=StrategyJsonCodec.position_sizing_from_dict(model.position_sizing),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _to_model(strategy: StrategyDefinition) -> StrategyModel:
        return StrategyModel(
            id=strategy.id,
            user_id=strategy.user_id,
            name=strategy.name,
            description=strategy.description,
            symbol=strategy.symbol,
            timeframe=strategy.timeframe,
            entry_rule=StrategyJsonCodec.group_to_dict(strategy.entry_rule),
            exit_rule=StrategyJsonCodec.group_to_dict(strategy.exit_rule),
            position_sizing=StrategyJsonCodec.position_sizing_to_dict(strategy.position_sizing),
            created_at=strategy.created_at,
            updated_at=strategy.updated_at,
        )

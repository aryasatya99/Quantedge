"""
Use Case: GetStrategyUseCase / ListStrategiesUseCase
"""

import uuid

from app.application.dto.strategy_dto import StrategyOutput
from app.domain.entities.strategy_definition import StrategyDefinition
from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.repositories.strategy_repository import StrategyRepository


def _to_output(strategy: StrategyDefinition) -> StrategyOutput:
    return StrategyOutput(
        id=strategy.id,
        name=strategy.name,
        description=strategy.description,
        symbol=strategy.symbol,
        timeframe=strategy.timeframe,
        entry_rule=strategy.entry_rule,
        exit_rule=strategy.exit_rule,
        position_sizing=strategy.position_sizing,
        condition_count=strategy.count_conditions(),
        created_at=strategy.created_at.isoformat(),
        updated_at=strategy.updated_at.isoformat(),
    )


class GetStrategyUseCase:
    """Use case untuk mengambil satu StrategyDefinition -- WAJIB cek ownership."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, strategy_id: uuid.UUID, user_id: uuid.UUID) -> StrategyOutput:
        strategy = await self._strategy_repository.find_by_id(strategy_id)
        if strategy is None:
            raise StrategyNotFoundError(f"Strategy dengan id {strategy_id} tidak ditemukan")
        if strategy.user_id != user_id:
            raise UnauthorizedStrategyAccessError(
                "Anda tidak memiliki akses untuk melihat strategy ini"
            )

        return _to_output(strategy)


class ListStrategiesUseCase:
    """Use case untuk mengambil seluruh StrategyDefinition milik user."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, user_id: uuid.UUID) -> list[StrategyOutput]:
        strategies = await self._strategy_repository.find_all_by_user(user_id)
        return [_to_output(s) for s in strategies]

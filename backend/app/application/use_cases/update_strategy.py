"""
Use Case: UpdateStrategyUseCase
"""

import uuid
from dataclasses import dataclass

from app.application.dto.strategy_dto import StrategyOutput
from app.domain.entities.strategy_definition import ConditionGroup, PositionSizing
from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.repositories.strategy_repository import StrategyRepository
from app.domain.services.strategy_validation_service import StrategyValidationService


@dataclass(frozen=True)
class UpdateStrategyInput:
    """Input untuk UpdateStrategyUseCase."""

    strategy_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str
    symbol: str | None
    timeframe: str | None
    entry_rule: ConditionGroup
    exit_rule: ConditionGroup
    position_sizing: PositionSizing


class UpdateStrategyUseCase:
    """Use case untuk memperbarui StrategyDefinition milik user -- WAJIB cek ownership."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, input_data: UpdateStrategyInput) -> StrategyOutput:
        strategy = await self._strategy_repository.find_by_id(input_data.strategy_id)
        if strategy is None:
            raise StrategyNotFoundError(f"Strategy dengan id {input_data.strategy_id} tidak ditemukan")
        if strategy.user_id != input_data.user_id:
            raise UnauthorizedStrategyAccessError(
                "Anda tidak memiliki akses untuk mengubah strategy ini"
            )

        strategy.update_definition(
            name=input_data.name,
            description=input_data.description,
            symbol=input_data.symbol,
            timeframe=input_data.timeframe,
            entry_rule=input_data.entry_rule,
            exit_rule=input_data.exit_rule,
            position_sizing=input_data.position_sizing,
        )

        StrategyValidationService.validate(strategy)

        saved = await self._strategy_repository.save(strategy)
        return StrategyOutput(
            id=saved.id,
            name=saved.name,
            description=saved.description,
            symbol=saved.symbol,
            timeframe=saved.timeframe,
            entry_rule=saved.entry_rule,
            exit_rule=saved.exit_rule,
            position_sizing=saved.position_sizing,
            condition_count=saved.count_conditions(),
            created_at=saved.created_at.isoformat(),
            updated_at=saved.updated_at.isoformat(),
        )

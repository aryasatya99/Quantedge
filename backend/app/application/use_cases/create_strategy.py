"""
Use Case: CreateStrategyUseCase
"""

from app.application.dto.strategy_dto import SaveStrategyInput, StrategyOutput
from app.domain.entities.strategy_definition import StrategyDefinition
from app.domain.repositories.strategy_repository import StrategyRepository
from app.domain.services.strategy_validation_service import StrategyValidationService


class CreateStrategyUseCase:
    """Use case untuk membuat StrategyDefinition baru milik user."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, input_data: SaveStrategyInput) -> StrategyOutput:
        strategy = StrategyDefinition.create_new(
            user_id=input_data.user_id,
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

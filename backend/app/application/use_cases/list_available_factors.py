"""
Use Case: ListAvailableFactorsUseCase
"""

from app.application.dto.factor_model_dto import FactorDefinitionOutput
from app.domain.services.factor_model_service import FactorModelService


class ListAvailableFactorsUseCase:
    """Use case untuk mengambil whitelist factor generik yang didukung."""

    def execute(self) -> list[FactorDefinitionOutput]:
        return [
            FactorDefinitionOutput(
                factor_id=f.factor_id,
                name=f.name,
                description=f.description,
                category=f.category,
            )
            for f in FactorModelService.list_available_factors()
        ]

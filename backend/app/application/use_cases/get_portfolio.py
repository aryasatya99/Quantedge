"""
Use Case: GetPortfolioUseCase

Mengambil seluruh holding milik satu user, sebagai representasi
portfolio-nya.
"""

import uuid

from app.application.dto.portfolio_dto import HoldingOutput
from app.domain.repositories.holding_repository import HoldingRepository


class GetPortfolioUseCase:
    """Use case untuk mengambil seluruh holding (portfolio) milik user."""

    def __init__(self, holding_repository: HoldingRepository) -> None:
        self._holding_repository = holding_repository

    async def execute(self, user_id: uuid.UUID) -> list[HoldingOutput]:
        """Mengembalikan daftar holding milik user."""
        holdings = await self._holding_repository.find_all_by_user(user_id)
        return [
            HoldingOutput(
                id=h.id,
                symbol=str(h.symbol),
                quantity=h.quantity,
                average_buy_price=h.average_buy_price,
                total_cost=h.total_cost(),
            )
            for h in holdings
        ]

"""
Use Case: UpdateHoldingUseCase

Memperbarui quantity dan average_buy_price holding yang sudah ada,
dengan validasi kepemilikan (user hanya boleh mengubah holding miliknya).
"""

from app.application.dto.portfolio_dto import HoldingOutput, UpdateHoldingInput
from app.domain.exceptions.domain_exceptions import (
    HoldingNotFoundError,
    InvalidQuantityError,
    UnauthorizedHoldingAccessError,
)
from app.domain.repositories.holding_repository import HoldingRepository


class UpdateHoldingUseCase:
    """Use case untuk memperbarui holding yang sudah ada."""

    def __init__(self, holding_repository: HoldingRepository) -> None:
        self._holding_repository = holding_repository

    async def execute(self, input_data: UpdateHoldingInput) -> HoldingOutput:
        """Menjalankan alur update holding, dengan validasi kepemilikan."""
        if input_data.quantity <= 0:
            raise InvalidQuantityError("Quantity harus lebih besar dari nol")

        holding = await self._holding_repository.find_by_id(input_data.holding_id)
        if holding is None:
            raise HoldingNotFoundError(f"Holding tidak ditemukan: {input_data.holding_id}")

        if holding.user_id != input_data.user_id:
            raise UnauthorizedHoldingAccessError(
                "Anda tidak memiliki akses untuk mengubah holding ini"
            )

        holding.update_position(input_data.quantity, input_data.average_buy_price)
        saved = await self._holding_repository.save(holding)

        return HoldingOutput(
            id=saved.id,
            symbol=str(saved.symbol),
            quantity=saved.quantity,
            average_buy_price=saved.average_buy_price,
            total_cost=saved.total_cost(),
        )

"""
Use Case: AddHoldingUseCase

Mengorkestrasi alur menambah holding baru ke portfolio user.

Jika user SUDAH punya holding untuk symbol yang sama, kita gabungkan
(average-in) posisinya alih-alih membuat baris baru -- ini merefleksikan
cara kerja portfolio sungguhan: membeli aset yang sama dua kali akan
memperbarui average buy price, bukan membuat dua posisi terpisah.

PENTING (P1-2 fix): matematika average-in dulunya dihitung di sini (baca
holding lama -> hitung di Python -> simpan) lewat dua operasi DB terpisah
(find_by_user_and_symbol lalu save) -- itu rentan lost-update race
condition kalau dua request "tambah holding" untuk symbol yang sama
datang bersamaan (lihat HoldingRepository.add_or_average_in). Sekarang
use case ini hanya menyiapkan data holding yang MASUK (incoming) dan
mendelegasikan seluruh baca-hitung-tulis ke repository sebagai SATU
operasi atomik -- use case tidak lagi tahu/peduli apakah hasilnya
insert baru atau average-in, itu murni detail persistence.
"""

from app.application.dto.portfolio_dto import AddHoldingInput, HoldingOutput
from app.domain.entities.holding import Holding
from app.domain.exceptions.domain_exceptions import InvalidQuantityError
from app.domain.repositories.holding_repository import HoldingRepository
from app.domain.value_objects.stock_symbol import StockSymbol


class AddHoldingUseCase:
    """Use case untuk menambah (atau menggabungkan) holding ke portfolio user."""

    def __init__(self, holding_repository: HoldingRepository) -> None:
        self._holding_repository = holding_repository

    async def execute(self, input_data: AddHoldingInput) -> HoldingOutput:
        """Menjalankan alur penambahan holding, mengembalikan holding hasil akhir."""
        if input_data.quantity <= 0:
            raise InvalidQuantityError("Quantity harus lebih besar dari nol")

        symbol = StockSymbol(input_data.symbol)
        incoming = Holding.create_new(
            user_id=input_data.user_id,
            symbol=symbol,
            quantity=input_data.quantity,
            average_buy_price=input_data.average_buy_price,
        )
        saved = await self._holding_repository.add_or_average_in(incoming)

        return HoldingOutput(
            id=saved.id,
            symbol=str(saved.symbol),
            quantity=saved.quantity,
            average_buy_price=saved.average_buy_price,
            total_cost=saved.total_cost(),
        )

"""
Domain Entity: Holding

Merepresentasikan satu posisi aset yang dimiliki user (misalnya
"0.5 BTC dibeli rata-rata di harga $60,000").

Menggunakan Decimal (bukan float) untuk quantity dan average_buy_price
karena ini data finansial -- floating point biasa rentan terhadap
rounding error yang tidak bisa diterima untuk perhitungan uang.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.value_objects.stock_symbol import StockSymbol


@dataclass
class Holding:
    """Merepresentasikan satu posisi holding aset milik user."""

    id: uuid.UUID
    user_id: uuid.UUID
    symbol: StockSymbol
    quantity: Decimal
    average_buy_price: Decimal
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def create_new(
        user_id: uuid.UUID,
        symbol: StockSymbol,
        quantity: Decimal,
        average_buy_price: Decimal,
    ) -> "Holding":
        """Factory method untuk membuat Holding baru."""
        now = datetime.now()
        return Holding(
            id=uuid.uuid4(),
            user_id=user_id,
            symbol=symbol,
            quantity=quantity,
            average_buy_price=average_buy_price,
            created_at=now,
            updated_at=now,
        )

    def total_cost(self) -> Decimal:
        """Total modal yang dikeluarkan untuk holding ini (quantity x avg buy price)."""
        return self.quantity * self.average_buy_price

    def update_position(self, quantity: Decimal, average_buy_price: Decimal) -> None:
        """Memperbarui jumlah dan harga rata-rata beli holding ini."""
        self.quantity = quantity
        self.average_buy_price = average_buy_price
        self.updated_at = datetime.now()

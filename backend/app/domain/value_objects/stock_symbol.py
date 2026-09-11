"""
Value Object: StockSymbol

Merepresentasikan kode ticker saham/aset (contoh: 'AAPL', 'GOOGL',
'BINANCE:BTCUSDT'). Batas panjang 20 karakter dipilih untuk
mengakomodasi format symbol dengan prefix exchange (seperti Finnhub
crypto symbol 'BINANCE:BTCUSDT' yang 15 karakter), bukan cuma ticker
saham polos.
"""

from dataclasses import dataclass

from app.domain.exceptions.domain_exceptions import InvalidSymbolError


@dataclass(frozen=True)
class StockSymbol:
    """Merepresentasikan kode ticker yang valid dan ternormalisasi (uppercase)."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().upper()
        if not normalized:
            raise InvalidSymbolError("Symbol tidak boleh kosong")
        if len(normalized) > 20:
            raise InvalidSymbolError(f"Symbol terlalu panjang: {normalized}")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value

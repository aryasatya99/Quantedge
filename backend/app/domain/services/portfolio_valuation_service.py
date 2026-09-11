"""
Domain Service: PortfolioValuationService

Kalkulasi nilai portfolio saat ini (fetch harga terkini per symbol +
menjumlahkan market value) -- diekstrak dari GeneratePortfolioReportUseCase
supaya bisa dipakai ulang oleh fitur lain yang butuh nilai portfolio
user (mis. Generic Factor Model) TANPA duplikasi logic fetch-harga.

Fail-open per symbol: kalau quote gagal diambil untuk satu symbol,
symbol itu dikecualikan dari total (bukan meng-gagalkan seluruh
kalkulasi) -- pemanggil WAJIB memeriksa `data_complete` sebelum
menganggap portfolio_value akurat.
"""

from dataclasses import dataclass

from app.domain.entities.holding import Holding
from app.domain.exceptions.domain_exceptions import MarketDataProviderError, QuoteNotFoundError
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.domain.value_objects.stock_symbol import StockSymbol


@dataclass(frozen=True)
class PortfolioValuation:
    """Hasil valuasi portfolio: harga per symbol, nilai total, dan status kelengkapan data."""

    prices: dict[str, float | None]
    portfolio_value: float
    data_complete: bool


class PortfolioValuationService:
    """Domain service untuk menghitung nilai portfolio saat ini dari Holding + harga terkini."""

    @staticmethod
    async def valuate(
        holdings: list[Holding], market_data_repository: MarketDataRepository
    ) -> PortfolioValuation:
        prices = await PortfolioValuationService._fetch_prices(holdings, market_data_repository)
        data_complete = all(prices.get(str(h.symbol)) is not None for h in holdings)
        portfolio_value = sum(
            float(h.quantity) * prices[str(h.symbol)]
            for h in holdings
            if prices.get(str(h.symbol)) is not None
        )
        return PortfolioValuation(
            prices=prices, portfolio_value=portfolio_value, data_complete=data_complete
        )

    @staticmethod
    async def _fetch_prices(
        holdings: list[Holding], market_data_repository: MarketDataRepository
    ) -> dict[str, float | None]:
        prices: dict[str, float | None] = {}
        for holding in holdings:
            symbol_str = str(holding.symbol)
            if symbol_str in prices:
                continue
            try:
                quote = await market_data_repository.get_quote(StockSymbol(symbol_str))
                prices[symbol_str] = quote.current_price
            except (MarketDataProviderError, QuoteNotFoundError):
                prices[symbol_str] = None
        return prices

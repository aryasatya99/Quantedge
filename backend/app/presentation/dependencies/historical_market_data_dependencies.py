"""
Dependency Injection: Historical Market Data Use Cases
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.core.config import get_settings
from app.infrastructure.database.session import get_db_session
from app.infrastructure.historical_market_data.binance_historical_market_data_provider import (
    BinanceHistoricalMarketDataProvider,
)
from app.infrastructure.historical_market_data.crypto_aware_historical_market_data_provider import (
    CryptoAwareHistoricalMarketDataProvider,
)
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from app.infrastructure.repositories.postgres_historical_price_repository import (
    PostgreSQLHistoricalPriceRepository,
)

_settings = get_settings()

# Providers tunggal (stateless, tidak butuh koneksi apa pun).
#
# EQUITIES: Massive tetap vendor historical data riil untuk saham/ETP --
# TIDAK diubah oleh perbaikan crypto-venue-consistency di bawah.
#
# CRYPTO: sebelumnya JUGA lewat Massive (ticker composite `X:<BASE>USD`),
# venue yang berbeda dari Finnhub/Binance yang dipakai live trade &
# quote crypto -- itulah akar penyebab audit selisih harga BTC live vs
# historical. Finnhub sendiri TIDAK BISA dipakai sebagai gantinya:
# `GET /crypto/candle` (dan `/stock/candle`) pada FINNHUB_API_KEY yang
# terpasang diverifikasi lewat panggilan API riil mengembalikan "You
# don't have access to this resource" (plan tidak termasuk endpoint
# candle sama sekali, untuk KEDUA asset class). Binance public klines
# API dipakai sebagai gantinya khusus crypto -- venue-nya PERSIS SAMA
# dengan live trade Finnhub (real Binance), publik, tanpa API key.
# `CryptoAwareHistoricalMarketDataProvider` merutekan berdasarkan
# `classify_symbol` (BUKAN hardcode symbol tertentu), jadi SEMUA symbol
# crypto (bukan cuma BTC) ikut Binance, dan equities tidak tersentuh.
_historical_market_data_provider = CryptoAwareHistoricalMarketDataProvider(
    default_provider=MassiveHistoricalMarketDataProvider(
        _settings.MASSIVE_API_KEY, _settings.MASSIVE_BASE_URL
    ),
    crypto_provider=BinanceHistoricalMarketDataProvider(_settings.BINANCE_BASE_URL),
)


async def get_historical_market_data_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GetHistoricalMarketDataUseCase:
    return GetHistoricalMarketDataUseCase(
        PostgreSQLHistoricalPriceRepository(session), _historical_market_data_provider
    )


async def get_return_series_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> GetReturnSeriesUseCase:
    return GetReturnSeriesUseCase(historical_market_data_use_case)

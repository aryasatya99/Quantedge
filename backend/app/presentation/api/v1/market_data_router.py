"""
Presentation Layer: Market Data Router

Menyediakan 2 jenis endpoint:
1. REST biasa: GET /market-data/quote/{symbol}, GET /market-data/search
2. WebSocket: /market-data/ws -- untuk live price streaming ke Flutter

Endpoint WebSocket ini adalah sisi "downstream" dari MarketDataBroadcaster
-- setiap client Flutter yang connect ke sini akan menerima update harga
real-time untuk symbol yang mereka subscribe, tanpa Flutter perlu tahu
apapun soal Finnhub.
"""

import json
import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import (
    HistoricalDataProviderUnavailableError,
    HistoricalMarketDataProviderError,
    InvalidHistoricalRangeError,
    InvalidPriceBarError,
    InvalidSymbolError,
    MarketDataProviderError,
    QuoteNotFoundError,
    UnsupportedMarketError,
)
from app.domain.value_objects.market_segment import MarketSegment, classify_symbol
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.market_data import market_data_state
from app.infrastructure.market_data.finnhub_repository import FinnhubMarketDataRepository
from app.infrastructure.market_data.live_candle_aggregator import TIMEFRAME_SECONDS
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)
from app.presentation.dependencies.market_data_dependencies import get_market_data_repository
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_historical_data
from app.presentation.schemas.historical_market_data_schema import HistoricalPricesResponseSchema

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market-data", tags=["Market Data"])


@router.get("/quote/{symbol}")
async def get_quote(
    symbol: str,
    repository: FinnhubMarketDataRepository = Depends(get_market_data_repository),
) -> dict:
    """Mengambil quote terkini untuk satu symbol saham/aset."""
    try:
        stock_symbol = StockSymbol(symbol)
        if classify_symbol(str(stock_symbol)) is MarketSegment.IDX_EQUITY:
            raise UnsupportedMarketError(
                f"Quote untuk {stock_symbol} (IDX) tidak tersedia -- tidak ada "
                "provider IDX riil yang terkonfigurasi saat ini."
            )
        quote = await repository.get_quote(stock_symbol)
    except InvalidSymbolError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnsupportedMarketError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except QuoteNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MarketDataProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {
        "symbol": str(quote.symbol),
        "current_price": quote.current_price,
        "change": quote.change,
        "percent_change": quote.percent_change,
        "high_price_today": quote.high_price_today,
        "low_price_today": quote.low_price_today,
        "open_price_today": quote.open_price_today,
        "previous_close": quote.previous_close,
        "is_up": quote.is_up,
        "timestamp": quote.timestamp.isoformat(),
    }


@router.get("/search")
async def search_symbol(
    q: str,
    repository: FinnhubMarketDataRepository = Depends(get_market_data_repository),
) -> list[dict]:
    """Mencari symbol berdasarkan kata kunci (nama perusahaan/ticker)."""
    try:
        return await repository.search_symbol(q)
    except MarketDataProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get(
    "/historical",
    response_model=HistoricalPricesResponseSchema,
    dependencies=[Depends(rate_limit_historical_data)],
)
async def get_historical_prices(
    symbol: str,
    start: date = Query(..., description="Tanggal mulai (inklusif)"),
    end: date = Query(..., description="Tanggal akhir (inklusif)"),
    interval: str = Query(
        "DAILY",
        description=(
            "Interval bar: DAILY, ONE_MINUTE, FIVE_MINUTE, FIFTEEN_MINUTE, "
            "ONE_HOUR, FOUR_HOUR. Interval intraday selalu fetch langsung dari "
            "vendor (tidak di-cache)."
        ),
    ),
    use_case: GetHistoricalMarketDataUseCase = Depends(get_historical_market_data_use_case),
) -> HistoricalPricesResponseSchema:
    """
    Mengambil data historis OHLCV untuk satu symbol. Publik (tanpa
    autentikasi), konsisten dengan GET /market-data/quote dan
    GET /market-data/search -- data historis harga bukan data pribadi
    milik user mana pun.

    CATATAN: MassiveHistoricalMarketDataProvider adalah vendor
    historical data riil yang terpasang di production -- endpoint ini
    mengembalikan 503 hanya kalau vendor gagal total (mis. tidak
    terkonfigurasi -- lihat HistoricalDataProviderUnavailableError) dan
    502 kalau vendor terpasang tapi permintaan spesifik ini gagal
    (mis. rate limit/auth/network Massive -- lihat
    HistoricalMarketDataProviderError), KECUALI data untuk
    symbol+rentang tersebut sudah pernah tersimpan di database
    (cache-aside, lihat GetHistoricalMarketDataUseCase).
    """
    try:
        result = await use_case.execute(
            GetHistoricalPricesInput(symbol=symbol, start_date=start, end_date=end, interval=interval)
        )
    except InvalidSymbolError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidHistoricalRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidPriceBarError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except HistoricalMarketDataProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except HistoricalDataProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return HistoricalPricesResponseSchema(
        symbol=result.symbol,
        interval=result.interval,
        bars=[b.__dict__ for b in result.bars],
    )


@router.websocket("/ws")
async def market_data_websocket(websocket: WebSocket) -> None:
    """
    Endpoint WebSocket untuk live price streaming.

    Protokol berbasis JSON:
    - Client kirim: {"action": "subscribe", "symbol": "AAPL"} (trade mentah)
    - Client kirim: {"action": "unsubscribe", "symbol": "AAPL"}
    - Client kirim: {"action": "subscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": "1m"}
    - Client kirim: {"action": "unsubscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": "1m"}
    - Server kirim trade: {"t": <timestamp>, "p": <price>, "v": <volume>, "s": <symbol>}
    - Server kirim candle: {"type": "candle", "symbol", "timeframe", "t": <bucket_start_ms>,
      "o", "h", "l", "c", "v", "closed": <bool>} -- HANYA dibangun dari trade REAL
      (lihat LiveCandleAggregator), tidak pernah fabricated.
    - Server kirim error: {"type": "error", "symbol", "reason": "UNSUPPORTED_MARKET", "message": "..."}
      kalau symbol termasuk pasar yang tidak ada provider real-time-nya (mis. IDX).
    - Server kirim error: {"type": "error", "symbol", "reason": "INVALID_TIMEFRAME", "message": "..."}
      kalau timeframe subscribe_candles/unsubscribe_candles bukan salah satu dari
      LiveCandleAggregator.TIMEFRAME_SECONDS (1m/5m/15m/30m/1h/4h/1D).
    """
    await websocket.accept()
    logger.info("Client WebSocket connected")
    broadcaster = market_data_state.get_broadcaster()
    subscribed_symbols: set[str] = set()
    subscribed_candles: set[tuple[str, str]] = set()

    try:
        while True:
            raw_message = await websocket.receive_text()
            message = json.loads(raw_message)
            action = message.get("action")
            symbol = message.get("symbol", "").upper()
            timeframe = message.get("timeframe")

            if symbol and classify_symbol(symbol) is MarketSegment.IDX_EQUITY and action in (
                "subscribe",
                "subscribe_candles",
            ):
                await websocket.send_json(
                    {
                        "type": "error",
                        "symbol": symbol,
                        "reason": "UNSUPPORTED_MARKET",
                        "message": (
                            f"Real-time data untuk {symbol} (IDX) tidak tersedia -- "
                            "tidak ada provider IDX riil yang terkonfigurasi."
                        ),
                    }
                )
                continue

            if (
                action in ("subscribe_candles", "unsubscribe_candles")
                and timeframe is not None
                and timeframe not in TIMEFRAME_SECONDS
            ):
                # Boundary validation -- MENCEGAH string arbitrary
                # mencapai LiveCandleAggregator.on_trade(), yang akan
                # melempar ValueError dan (sebelum fix M22) mematikan
                # listener Finnhub yang di-share semua client/symbol.
                # TIMEFRAME_SECONDS adalah SATU-SATUNYA sumber kebenaran
                # timeframe valid (diimpor langsung dari aggregator,
                # bukan didaftar ulang di sini) supaya tidak bisa
                # tidak-sinkron.
                await websocket.send_json(
                    {
                        "type": "error",
                        "symbol": symbol,
                        "reason": "INVALID_TIMEFRAME",
                        "message": (
                            f"Timeframe {timeframe!r} tidak didukung untuk live candle. "
                            f"Timeframe valid: {sorted(TIMEFRAME_SECONDS)}."
                        ),
                    }
                )
                continue

            if action == "subscribe" and symbol:
                logger.info(f"Client subscribed to symbol: {symbol}")
                await broadcaster.subscribe_client(websocket, symbol)
                subscribed_symbols.add(symbol)
            elif action == "unsubscribe" and symbol:
                await broadcaster.unsubscribe_client(websocket, symbol)
                subscribed_symbols.discard(symbol)
            elif action == "subscribe_candles" and symbol and timeframe:
                logger.info(f"Client subscribed to candles: {symbol} {timeframe}")
                await broadcaster.subscribe_client_candles(websocket, symbol, timeframe)
                subscribed_candles.add((symbol, timeframe))
            elif action == "unsubscribe_candles" and symbol and timeframe:
                await broadcaster.unsubscribe_client_candles(websocket, symbol, timeframe)
                subscribed_candles.discard((symbol, timeframe))

    except WebSocketDisconnect:
        logger.info("Client WebSocket disconnect")
    finally:
        await broadcaster.remove_client_entirely(websocket)

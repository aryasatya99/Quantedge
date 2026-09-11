"""
Integration Test: WS /market-data/ws -- timeframe boundary validation (M22)

Regression coverage for the confirmed M21 bug: a client subscribing to
live candles with an unsupported timeframe (e.g. the Flutter symbol
detail page's default "1D" tab, before LiveCandleAggregator supported
it) must be rejected explicitly at the WebSocket boundary -- it must
NEVER reach MarketDataBroadcaster.subscribe_client_candles() /
LiveCandleAggregator.on_trade(), which is what previously raised an
uncaught ValueError and killed the shared Finnhub listener for every
symbol and client.

Uses a fake broadcaster (never touches the real Finnhub API) swapped
into `market_data_state.market_data_broadcaster` for the duration of
each test, then restored -- app startup/shutdown (lifespan) is real,
but lazy, so it never actually connects to anything.
"""

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.market_data import market_data_state
from app.main import app


class _FakeBroadcaster:
    def __init__(self) -> None:
        self.subscribe_client_calls: list[str] = []
        self.subscribe_candle_calls: list[tuple[str, str]] = []
        self.unsubscribe_candle_calls: list[tuple[str, str]] = []

    async def subscribe_client(self, websocket, symbol: str) -> None:
        self.subscribe_client_calls.append(symbol)

    async def unsubscribe_client(self, websocket, symbol: str) -> None:
        pass

    async def subscribe_client_candles(self, websocket, symbol: str, timeframe: str) -> None:
        self.subscribe_candle_calls.append((symbol, timeframe))

    async def unsubscribe_client_candles(self, websocket, symbol: str, timeframe: str) -> None:
        self.unsubscribe_candle_calls.append((symbol, timeframe))

    async def remove_client_entirely(self, websocket) -> None:
        pass


@pytest.fixture
def fake_broadcaster():
    broadcaster = _FakeBroadcaster()
    with TestClient(app):
        previous = market_data_state.market_data_broadcaster
        market_data_state.market_data_broadcaster = broadcaster
        try:
            yield broadcaster
        finally:
            market_data_state.market_data_broadcaster = previous


class TestSubscribeCandlesTimeframeValidation:
    @pytest.mark.parametrize("timeframe", ["1m", "5m", "15m", "30m", "1h", "4h", "1D"])
    def test_every_supported_timeframe_reaches_the_broadcaster(self, fake_broadcaster, timeframe):
        with TestClient(app).websocket_connect("/api/v1/market-data/ws") as ws:
            ws.send_json(
                {"action": "subscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": timeframe}
            )
            ws.close()

        assert ("BINANCE:BTCUSDT", timeframe) in fake_broadcaster.subscribe_candle_calls

    def test_1d_is_accepted_the_confirmed_m21_bug_is_fixed(self, fake_broadcaster):
        """1D used to raise ValueError deep in LiveCandleAggregator and kill the
        shared listener; it must now be accepted like any other timeframe."""
        with TestClient(app).websocket_connect("/api/v1/market-data/ws") as ws:
            ws.send_json(
                {"action": "subscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": "1D"}
            )
            ws.close()

        assert ("BINANCE:BTCUSDT", "1D") in fake_broadcaster.subscribe_candle_calls

    @pytest.mark.parametrize("bad_timeframe", ["2h", "1w", "daily", "", "1M", "abc"])
    def test_invalid_timeframe_is_rejected_and_never_reaches_broadcaster(
        self, fake_broadcaster, bad_timeframe
    ):
        with TestClient(app).websocket_connect("/api/v1/market-data/ws") as ws:
            ws.send_json(
                {"action": "subscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": bad_timeframe}
            )
            response = ws.receive_json()
            ws.close()

        assert response["type"] == "error"
        assert response["reason"] == "INVALID_TIMEFRAME"
        assert fake_broadcaster.subscribe_candle_calls == []

    def test_invalid_timeframe_on_unsubscribe_candles_is_also_rejected(self, fake_broadcaster):
        with TestClient(app).websocket_connect("/api/v1/market-data/ws") as ws:
            ws.send_json(
                {"action": "unsubscribe_candles", "symbol": "BINANCE:BTCUSDT", "timeframe": "not-real"}
            )
            response = ws.receive_json()
            ws.close()

        assert response["type"] == "error"
        assert response["reason"] == "INVALID_TIMEFRAME"
        assert fake_broadcaster.unsubscribe_candle_calls == []

    def test_raw_trade_subscribe_without_timeframe_is_unaffected(self, fake_broadcaster):
        """action=subscribe (raw trades) never carries a timeframe -- validation
        must not accidentally block it."""
        with TestClient(app).websocket_connect("/api/v1/market-data/ws") as ws:
            ws.send_json({"action": "subscribe", "symbol": "BINANCE:BTCUSDT"})
            ws.close()

        assert "BINANCE:BTCUSDT" in fake_broadcaster.subscribe_client_calls

"""
Unit Tests: MarketDataBroadcaster

Verifies:
- ensure_connected() is called on EVERY subscribe_client(), not only
  when the broadcaster's own subscriber count happens to read zero --
  this is the fix for a real race condition observed during manual
  validation (rapid disconnect of one symbol immediately followed by a
  subscribe for a different symbol could see a stale "not idle" read
  and skip reconnecting, then fail to send the subscribe message on a
  closed connection).
- per-symbol reference counting (subscribe/unsubscribe Finnhub only on
  the first/last client for that symbol).
- routing a trade to the correct symbol's subscribers only.
- multiple clients on the same symbol all receive the trade.
- dead client connections are pruned without raising.
- disconnect cleanup (remove_client_entirely) unsubscribes every
  symbol a client was on.

Uses a fake FinnhubWebSocketClient double -- never touches the real
Finnhub API.
"""

import pytest

from app.infrastructure.market_data.broadcaster import MarketDataBroadcaster


class _FakeFinnhubClient:
    def __init__(self) -> None:
        self.ensure_connected_calls = 0
        self.subscribed: list[str] = []
        self.unsubscribed: list[str] = []
        self.disconnect_if_idle_calls = 0
        self.is_connected = False

    def set_trade_callback(self, callback) -> None:
        self._callback = callback

    async def ensure_connected(self) -> None:
        self.ensure_connected_calls += 1
        self.is_connected = True

    async def subscribe(self, symbol: str) -> None:
        self.subscribed.append(symbol)

    async def unsubscribe(self, symbol: str) -> None:
        self.unsubscribed.append(symbol)

    async def disconnect_if_idle(self) -> None:
        self.disconnect_if_idle_calls += 1
        self.is_connected = False


class _FakeWebSocket:
    def __init__(self, name: str, should_fail_send: bool = False) -> None:
        self.name = name
        self.should_fail_send = should_fail_send
        self.sent: list[dict] = []

    async def send_json(self, data: dict) -> None:
        if self.should_fail_send:
            raise RuntimeError("connection closed")
        self.sent.append(data)


@pytest.mark.asyncio
class TestSubscribeClient:
    async def test_ensure_connected_is_called_on_every_subscribe_not_only_when_idle(self):
        """Regression test for the race condition fixed in subscribe_client()."""
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws1, ws2 = _FakeWebSocket("ws1"), _FakeWebSocket("ws2")

        await broadcaster.subscribe_client(ws1, "AAPL")
        await broadcaster.subscribe_client(ws2, "BINANCE:BTCUSDT")

        # Previously this was only 1 (gated behind `was_idle`), which is
        # exactly the condition that allowed a stale-connection race.
        assert finnhub.ensure_connected_calls == 2

    async def test_finnhub_subscribe_called_once_per_symbol_first_client_only(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws1, ws2 = _FakeWebSocket("ws1"), _FakeWebSocket("ws2")

        await broadcaster.subscribe_client(ws1, "AAPL")
        await broadcaster.subscribe_client(ws2, "AAPL")

        assert finnhub.subscribed == ["AAPL"]

    async def test_finnhub_unsubscribe_called_only_when_last_client_for_symbol_leaves(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws1, ws2 = _FakeWebSocket("ws1"), _FakeWebSocket("ws2")

        await broadcaster.subscribe_client(ws1, "AAPL")
        await broadcaster.subscribe_client(ws2, "AAPL")

        await broadcaster.unsubscribe_client(ws1, "AAPL")
        assert finnhub.unsubscribed == []

        await broadcaster.unsubscribe_client(ws2, "AAPL")
        assert finnhub.unsubscribed == ["AAPL"]

    async def test_disconnect_if_idle_called_when_total_subscribers_reach_zero(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws1 = _FakeWebSocket("ws1")

        await broadcaster.subscribe_client(ws1, "AAPL")
        await broadcaster.unsubscribe_client(ws1, "AAPL")

        assert finnhub.disconnect_if_idle_calls == 1


@pytest.mark.asyncio
class TestTradeRouting:
    async def test_trade_routes_only_to_subscribers_of_the_matching_symbol(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        btc_ws, aapl_ws = _FakeWebSocket("btc"), _FakeWebSocket("aapl")

        await broadcaster.subscribe_client(btc_ws, "BINANCE:BTCUSDT")
        await broadcaster.subscribe_client(aapl_ws, "AAPL")

        await broadcaster._on_trade_received(
            {"data": [{"t": 1, "p": 63500.0, "v": 0.01, "s": "BINANCE:BTCUSDT"}]}
        )

        assert btc_ws.sent == [{"t": 1, "p": 63500.0, "v": 0.01, "s": "BINANCE:BTCUSDT"}]
        assert aapl_ws.sent == []

    async def test_trade_broadcasts_to_all_subscribers_of_the_same_symbol(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws1, ws2 = _FakeWebSocket("ws1"), _FakeWebSocket("ws2")

        await broadcaster.subscribe_client(ws1, "BINANCE:BTCUSDT")
        await broadcaster.subscribe_client(ws2, "BINANCE:BTCUSDT")

        await broadcaster._on_trade_received(
            {"data": [{"t": 1, "p": 63500.0, "v": 0.01, "s": "BINANCE:BTCUSDT"}]}
        )

        assert len(ws1.sent) == 1
        assert len(ws2.sent) == 1

    async def test_trade_for_unsubscribed_symbol_is_dropped_silently(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws = _FakeWebSocket("ws")
        await broadcaster.subscribe_client(ws, "AAPL")

        # Should not raise even though nobody subscribed to this symbol.
        await broadcaster._on_trade_received(
            {"data": [{"t": 1, "p": 1.0, "v": 1.0, "s": "BINANCE:ETHUSDT"}]}
        )

        assert ws.sent == []

    async def test_dead_connection_is_pruned_without_raising(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        dead_ws = _FakeWebSocket("dead", should_fail_send=True)
        alive_ws = _FakeWebSocket("alive")

        await broadcaster.subscribe_client(dead_ws, "AAPL")
        await broadcaster.subscribe_client(alive_ws, "AAPL")

        await broadcaster._on_trade_received(
            {"data": [{"t": 1, "p": 100.0, "v": 1.0, "s": "AAPL"}]}
        )

        assert alive_ws.sent == [{"t": 1, "p": 100.0, "v": 1.0, "s": "AAPL"}]
        assert dead_ws not in broadcaster._subscribers["AAPL"]


@pytest.mark.asyncio
class TestClientDisconnectCleanup:
    async def test_remove_client_entirely_unsubscribes_every_symbol_the_client_was_on(self):
        finnhub = _FakeFinnhubClient()
        broadcaster = MarketDataBroadcaster(finnhub)
        ws = _FakeWebSocket("ws")

        await broadcaster.subscribe_client(ws, "AAPL")
        await broadcaster.subscribe_client(ws, "BINANCE:BTCUSDT")

        await broadcaster.remove_client_entirely(ws)

        assert set(finnhub.unsubscribed) == {"AAPL", "BINANCE:BTCUSDT"}
        assert finnhub.disconnect_if_idle_calls == 1

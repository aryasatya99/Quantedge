"""
Unit test: FinnhubWebSocketClient resubscribes existing symbols on reconnect.

Regression test for a real bug found during manual verification:
MarketDataBroadcaster only calls FinnhubWebSocketClient.subscribe(symbol)
on a "first subscriber" transition. If the upstream Finnhub connection
drops unexpectedly and ensure_connected() opens a brand new connection,
symbols that already had subscribers before the drop would never be
resubscribed on the new connection -- clients believed they were still
subscribed but silently stopped receiving trades.
"""

import json

import pytest

from app.infrastructure.market_data.finnhub_websocket_client import FinnhubWebSocketClient


class _FakeConnection:
    def __init__(self) -> None:
        self.sent: list[str] = []
        self.close_code = None

    async def send(self, message: str) -> None:
        self.sent.append(message)

    async def close(self) -> None:
        self.close_code = 1000

    def __aiter__(self):
        return self

    async def __anext__(self):
        raise StopAsyncIteration


@pytest.mark.asyncio
async def test_reconnect_resubscribes_symbols_that_already_had_subscribers(monkeypatch):
    connections: list[_FakeConnection] = []

    async def fake_connect(url):
        conn = _FakeConnection()
        connections.append(conn)
        return conn

    import app.infrastructure.market_data.finnhub_websocket_client as module

    monkeypatch.setattr(module.websockets, "connect", fake_connect)

    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")

    await client.ensure_connected()
    await client.subscribe("BINANCE:BTCUSDT")
    assert json.loads(connections[0].sent[-1]) == {"type": "subscribe", "symbol": "BINANCE:BTCUSDT"}

    # Simulate an unexpected drop: connection object replaced, listen task
    # torn down, but the client never called unsubscribe() -- it still
    # believes it wants BTCUSDT.
    client._connection = None

    # Broadcaster only re-triggers subscribe() for a NEW first-time symbol,
    # never for BTCUSDT again -- ensure_connected() alone must restore it.
    await client.ensure_connected()

    new_conn = connections[-1]
    assert new_conn is not connections[0]
    sent_messages = [json.loads(m) for m in new_conn.sent]
    assert {"type": "subscribe", "symbol": "BINANCE:BTCUSDT"} in sent_messages


@pytest.mark.asyncio
async def test_reconnect_with_no_prior_symbols_sends_nothing(monkeypatch):
    connections: list[_FakeConnection] = []

    async def fake_connect(url):
        conn = _FakeConnection()
        connections.append(conn)
        return conn

    import app.infrastructure.market_data.finnhub_websocket_client as module

    monkeypatch.setattr(module.websockets, "connect", fake_connect)

    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")
    await client.ensure_connected()

    assert connections[0].sent == []

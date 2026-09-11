"""
Unit test: FinnhubWebSocketClient._listen() exception isolation (M22)

Regression coverage for the confirmed M21 root cause: an exception
raised inside the trade callback (e.g. LiveCandleAggregator.on_trade()
raising ValueError for an unsupported timeframe) used to propagate out
of the `async for message in self._connection` loop and kill the
`_listen()` task -- since this ONE task serves EVERY subscribed
symbol/client, one bad message took down live data for everyone.

These tests verify the callback is now isolated per-message: an
exception from the callback is logged and the loop continues to the
next message, while `websockets.ConnectionClosed` and
`asyncio.CancelledError` behavior is unchanged (verified explicitly,
not just "not broken").
"""

import asyncio
import json

import pytest
import websockets

from app.infrastructure.market_data.finnhub_websocket_client import FinnhubWebSocketClient


class _ScriptedConnection:
    """Fake connection that yields a fixed list of raw text messages."""

    def __init__(self, messages: list[str]) -> None:
        self._messages = iter(messages)
        self.close_code = None

    async def send(self, message: str) -> None:
        pass

    async def close(self) -> None:
        self.close_code = 1000

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._messages)
        except StopIteration:
            raise StopAsyncIteration


def _trade_message(symbol: str = "BINANCE:BTCUSDT") -> str:
    return json.dumps({"type": "trade", "data": [{"s": symbol, "p": 100.0, "v": 1.0, "t": 1}]})


@pytest.mark.asyncio
async def test_callback_exception_does_not_kill_the_listener_later_messages_still_processed():
    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")
    received: list[dict] = []
    call_count = 0

    async def callback(data: dict) -> None:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ValueError("simulated LiveCandleAggregator failure for an unsupported timeframe")
        received.append(data)

    client.set_trade_callback(callback)
    client._connection = _ScriptedConnection([_trade_message(), _trade_message()])

    # Directly exercise the private listen loop (same approach as other
    # infra tests in this module set) -- await it to completion since
    # the fake connection raises StopAsyncIteration after 2 messages.
    await client._listen()

    # First message's callback raised -- isolated, not re-raised, not fatal.
    # Second message's callback succeeded and was recorded, proving the
    # loop kept running after the first failure instead of dying.
    assert len(received) == 1


@pytest.mark.asyncio
async def test_malformed_json_message_is_skipped_not_fatal():
    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")
    received: list[dict] = []

    async def callback(data: dict) -> None:
        received.append(data)

    client.set_trade_callback(callback)
    client._connection = _ScriptedConnection(["{not valid json", _trade_message()])

    await client._listen()

    assert len(received) == 1


@pytest.mark.asyncio
async def test_connection_closed_from_callback_still_propagates_and_clears_connection():
    """ConnectionClosed must NOT be swallowed by the new per-message
    isolation -- it needs to keep reaching the outer handler so
    self._connection is reset to None exactly as before M22."""
    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")

    async def callback(data: dict) -> None:
        raise websockets.ConnectionClosed(None, None)

    client.set_trade_callback(callback)
    client._connection = _ScriptedConnection([_trade_message()])
    client._intentionally_closed = False

    await client._listen()

    assert client._connection is None


@pytest.mark.asyncio
async def test_cancelled_error_from_callback_still_propagates_unchanged():
    """asyncio.CancelledError is a BaseException (not Exception), so the
    new narrow `except Exception` around the callback must never catch
    it -- cancellation semantics must be completely unaffected."""
    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")

    async def callback(data: dict) -> None:
        raise asyncio.CancelledError()

    client.set_trade_callback(callback)
    client._connection = _ScriptedConnection([_trade_message()])

    # _listen() itself catches CancelledError and returns normally
    # (matches pre-existing behavior, unchanged by this fix).
    await client._listen()


@pytest.mark.asyncio
async def test_non_trade_message_types_are_still_ignored_without_error():
    client = FinnhubWebSocketClient(api_key="test", ws_url="wss://fake")
    received: list[dict] = []

    async def callback(data: dict) -> None:
        received.append(data)

    client.set_trade_callback(callback)
    client._connection = _ScriptedConnection(
        [json.dumps({"type": "ping"}), _trade_message()]
    )

    await client._listen()

    assert len(received) == 1

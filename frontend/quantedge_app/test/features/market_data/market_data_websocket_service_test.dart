// Unit tests: MarketDataWebSocketService
//
// Uses a real local WebSocket server (dart:io) -- verifies `connect()`
// is idempotent (a real bug fix): calling it multiple times, as
// `liveTradeStreamProvider`'s `.family` provider does once per distinct
// symbol, must reuse the SAME underlying connection/broadcast stream
// instead of opening a new WebSocketChannel every time (which silently
// orphaned previous connections and caused unreliable live ticks).

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/data/market_data_websocket_service.dart';
import 'package:quantedge_app/features/market_data/domain/live_trade.dart';

void main() {
  group('MarketDataWebSocketService', () {
    late HttpServer server;
    int connectionCount = 0;
    final receivedMessages = <String>[];

    setUp(() async {
      connectionCount = 0;
      receivedMessages.clear();
      server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      server.listen((request) async {
        if (WebSocketTransformer.isUpgradeRequest(request)) {
          connectionCount++;
          final socket = await WebSocketTransformer.upgrade(request);
          socket.listen((message) => receivedMessages.add(message as String));
        }
      });
    });

    tearDown(() async {
      await server.close(force: true);
    });

    test(
        'connect() is idempotent -- reuses the same connection/stream '
        'across multiple calls (as the .family provider does per symbol)',
        () async {
      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${server.address.address}:${server.port}';

      final streamA = service.connect(wsUrl);
      final streamB = service.connect(wsUrl);
      final streamC = service.connect(wsUrl);

      // Give the server a moment to register the upgrade.
      await Future<void>.delayed(const Duration(milliseconds: 200));

      expect(identical(streamA, streamB), isTrue);
      expect(identical(streamB, streamC), isTrue);
      expect(connectionCount, 1,
          reason: 'connect() must open exactly ONE underlying WebSocket '
              'connection no matter how many times it is called.');

      service.disconnect();
    });

    test('subscribe/unsubscribe send messages on the shared connection',
        () async {
      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${server.address.address}:${server.port}';

      service.connect(wsUrl);
      await Future<void>.delayed(const Duration(milliseconds: 200));

      service.subscribe('BINANCE:BTCUSDT');
      service.subscribe('AAPL');
      service.unsubscribe('AAPL');
      await Future<void>.delayed(const Duration(milliseconds: 200));

      expect(receivedMessages, [
        json.encode({'action': 'subscribe', 'symbol': 'BINANCE:BTCUSDT'}),
        json.encode({'action': 'subscribe', 'symbol': 'AAPL'}),
        json.encode({'action': 'unsubscribe', 'symbol': 'AAPL'}),
      ]);

      service.disconnect();
    });

    test(
        'the shared stream delivers real trade messages to multiple '
        'listeners (broadcast), decoded as LiveTrade', () async {
      final tradeServer =
          await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => tradeServer.close(force: true));
      tradeServer.listen((request) async {
        if (WebSocketTransformer.isUpgradeRequest(request)) {
          final socket = await WebSocketTransformer.upgrade(request);
          socket.add(json.encode({
            't': 1700000000000,
            'p': 63500.5,
            'v': 0.01,
            's': 'BINANCE:BTCUSDT'
          }));
        }
      });

      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${tradeServer.address.address}:${tradeServer.port}';
      final stream = service.connect(wsUrl);

      final firstListener = stream.first;
      final secondListener = stream.first;

      final results = await Future.wait([firstListener, secondListener])
          .timeout(const Duration(seconds: 5));

      for (final trade in results) {
        expect(trade, isA<LiveTrade>());
        expect(trade.symbol, 'BINANCE:BTCUSDT');
        expect(trade.price, 63500.5);
      }

      service.disconnect();
    });

    test(
        'subscribe_candles/unsubscribe_candles send the right protocol messages',
        () async {
      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${server.address.address}:${server.port}';

      service.connect(wsUrl);
      await Future<void>.delayed(const Duration(milliseconds: 200));

      service.subscribeCandles('BINANCE:BTCUSDT', '1m');
      service.unsubscribeCandles('BINANCE:BTCUSDT', '1m');
      await Future<void>.delayed(const Duration(milliseconds: 200));

      expect(receivedMessages, [
        json.encode({
          'action': 'subscribe_candles',
          'symbol': 'BINANCE:BTCUSDT',
          'timeframe': '1m',
        }),
        json.encode({
          'action': 'unsubscribe_candles',
          'symbol': 'BINANCE:BTCUSDT',
          'timeframe': '1m',
        }),
      ]);

      service.disconnect();
    });

    test(
        'candleStream decodes candle events and does not leak into tradeStream',
        () async {
      final candleServer =
          await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => candleServer.close(force: true));
      candleServer.listen((request) async {
        if (WebSocketTransformer.isUpgradeRequest(request)) {
          final socket = await WebSocketTransformer.upgrade(request);
          socket.add(json.encode({
            'type': 'candle',
            'symbol': 'BINANCE:BTCUSDT',
            'timeframe': '1m',
            't': 1700000000000,
            'o': 100.0,
            'h': 102.0,
            'l': 99.0,
            'c': 101.0,
            'v': 5.0,
            'closed': false,
          }));
        }
      });

      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${candleServer.address.address}:${candleServer.port}';
      final tradeStream = service.connect(wsUrl);
      final candleStream = service.candleStream(wsUrl);

      final candle =
          await candleStream.first.timeout(const Duration(seconds: 5));
      expect(candle.symbol, 'BINANCE:BTCUSDT');
      expect(candle.open, 100.0);
      expect(candle.high, 102.0);
      expect(candle.low, 99.0);
      expect(candle.close, 101.0);
      expect(candle.closed, isFalse);

      // The candle message must never be misinterpreted as a trade.
      expect(tradeStream.timeout(const Duration(milliseconds: 300)).first,
          throwsA(isA<Object>()));

      service.disconnect();
    });

    test(
        'every successive candle tick in the same bucket arrives as its own '
        'immediate stream event, in order, none dropped/coalesced/delayed',
        () async {
      final tickServer = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => tickServer.close(force: true));
      final closes = [
        100.0,
        101.0,
        99.0,
        102.0
      ]; // matches the product spec example
      tickServer.listen((request) async {
        if (WebSocketTransformer.isUpgradeRequest(request)) {
          final socket = await WebSocketTransformer.upgrade(request);
          for (final close in closes) {
            socket.add(json.encode({
              'type': 'candle',
              'symbol': 'BINANCE:BTCUSDT',
              'timeframe': '1m',
              't': 1700000000000,
              'o': 100.0,
              'h': close > 100.0 ? close : 100.0,
              'l': close < 100.0 ? close : 100.0,
              'c': close,
              'v': 1.0,
              'closed': false,
            }));
          }
        }
      });

      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${tickServer.address.address}:${tickServer.port}';
      final candleStream = service.candleStream(wsUrl);

      final received = await candleStream
          .take(closes.length)
          .toList()
          .timeout(const Duration(seconds: 5));

      expect(received.map((c) => c.close).toList(), closes,
          reason: 'each tick must be delivered as a distinct, immediate '
              'event -- no batching/sampling that would merge or drop ticks');
      expect(received[3].high, 102.0);
      expect(received[2].low, 99.0);

      service.disconnect();
    });

    test('disconnect() clears state so a later connect() reconnects', () async {
      final service = MarketDataWebSocketService();
      final wsUrl = 'ws://${server.address.address}:${server.port}';

      service.connect(wsUrl);
      await Future<void>.delayed(const Duration(milliseconds: 200));
      service.disconnect();

      service.connect(wsUrl);
      await Future<void>.delayed(const Duration(milliseconds: 200));

      expect(connectionCount, 2);
      service.disconnect();
    });
  });
}

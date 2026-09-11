// Unit tests: MarketDataRepository.getHistoricalPrices retry behavior.
//
// Regression coverage for "5m timeframe sometimes fails with HTTP 502":
// 502/503/504 from the backend/gateway are transient failures and must
// be retried automatically (exponential backoff, max 3 retries); 4xx
// errors (400/401/403/404) must NOT be retried since retrying can't fix
// a malformed/unauthorized request.

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/data/market_data_repository.dart';

/// A minimal fake [HttpClientAdapter] that returns a scripted sequence of
/// responses (or throws) for each successive call -- lets tests exercise
/// the repository's retry loop without a real network/backend.
class _ScriptedAdapter implements HttpClientAdapter {
  _ScriptedAdapter(this._responses);

  final List<_ScriptedResponse> _responses;
  int callCount = 0;
  final List<Duration> requestGaps = [];
  DateTime? _lastCallTime;

  @override
  void close({bool force = false}) {}

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    final now = DateTime.now();
    if (_lastCallTime != null) {
      requestGaps.add(now.difference(_lastCallTime!));
    }
    _lastCallTime = now;

    final scripted = _responses[callCount];
    callCount++;

    if (scripted.statusCode >= 400) {
      return ResponseBody.fromString(
        json.encode(scripted.body ?? {'error': 'boom'}),
        scripted.statusCode,
        headers: {
          Headers.contentTypeHeader: [Headers.jsonContentType],
        },
      );
    }
    return ResponseBody.fromString(
      json.encode(scripted.body),
      scripted.statusCode,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }
}

class _ScriptedResponse {
  const _ScriptedResponse(this.statusCode, [this.body]);
  final int statusCode;
  final Map<String, dynamic>? body;
}

Map<String, dynamic> _historicalResponse({int bars = 2}) {
  return {
    'symbol': 'BINANCE:BTCUSD',
    'interval': 'FIVE_MINUTE',
    'bars': List.generate(
      bars,
      (i) => {
        'date': '2026-08-17',
        'timestamp': '2026-08-17T10:0$i:00Z',
        'open': 100.0 + i,
        'high': 101.0 + i,
        'low': 99.0 + i,
        'close': 100.5 + i,
        'adjusted_close': null,
        'volume': 10 + i,
      },
    ),
  };
}

Dio _dioWithAdapter(_ScriptedAdapter adapter) {
  return Dio()..httpClientAdapter = adapter;
}

void main() {
  group('MarketDataRepository.getHistoricalPrices retry', () {
    test('succeeds immediately when the first response is 200', () async {
      final adapter = _ScriptedAdapter([
        _ScriptedResponse(200, _historicalResponse()),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      final result = await repo.getHistoricalPrices(
        symbol: 'BINANCE:BTCUSD',
        start: DateTime(2026, 8, 15),
        end: DateTime(2026, 8, 17),
        interval: 'FIVE_MINUTE',
        timeframeLabel: '5m',
      );

      expect(result.bars.length, 2);
      expect(adapter.callCount, 1);
    });

    test('retries a 502 and succeeds on the 2nd attempt', () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(502),
        _ScriptedResponse(200, _historicalResponse()),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      final result = await repo.getHistoricalPrices(
        symbol: 'BINANCE:BTCUSD',
        start: DateTime(2026, 8, 15),
        end: DateTime(2026, 8, 17),
        interval: 'FIVE_MINUTE',
        timeframeLabel: '5m',
      );

      expect(result.bars.length, 2);
      expect(adapter.callCount, 2);
      expect(
          adapter.requestGaps.single.inMilliseconds, greaterThanOrEqualTo(450));
    });

    test('retries 503 then 504 then succeeds on the 4th (final) attempt',
        () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(503),
        const _ScriptedResponse(504),
        const _ScriptedResponse(502),
        _ScriptedResponse(200, _historicalResponse()),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      final result = await repo.getHistoricalPrices(
        symbol: 'BINANCE:BTCUSD',
        start: DateTime(2026, 8, 15),
        end: DateTime(2026, 8, 17),
        interval: 'FIVE_MINUTE',
        timeframeLabel: '5m',
      );

      expect(result.bars.length, 2);
      expect(adapter.callCount, 4);
      // Exponential backoff: ~500ms, ~1000ms, ~2000ms between the 4 tries.
      expect(adapter.requestGaps[0].inMilliseconds, greaterThanOrEqualTo(450));
      expect(adapter.requestGaps[1].inMilliseconds, greaterThanOrEqualTo(950));
      expect(adapter.requestGaps[2].inMilliseconds, greaterThanOrEqualTo(1950));
    });

    test(
        'gives up after exactly 3 retries (4 total attempts) on persistent 502',
        () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(502),
        const _ScriptedResponse(502),
        const _ScriptedResponse(502),
        const _ScriptedResponse(502),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      await expectLater(
        repo.getHistoricalPrices(
          symbol: 'BINANCE:BTCUSD',
          start: DateTime(2026, 8, 15),
          end: DateTime(2026, 8, 17),
          interval: 'FIVE_MINUTE',
          timeframeLabel: '5m',
        ),
        throwsA(isA<DioException>()),
      );
      expect(adapter.callCount, 4);
    });

    test('does NOT retry a 404 (not a transient error)', () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(404),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      await expectLater(
        repo.getHistoricalPrices(
          symbol: 'BINANCE:BTCUSD',
          start: DateTime(2026, 8, 15),
          end: DateTime(2026, 8, 17),
          interval: 'FIVE_MINUTE',
          timeframeLabel: '5m',
        ),
        throwsA(isA<DioException>()),
      );
      expect(adapter.callCount, 1);
    });

    test('does NOT retry a 400', () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(400),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      await expectLater(
        repo.getHistoricalPrices(
          symbol: 'BINANCE:BTCUSD',
          start: DateTime(2026, 8, 15),
          end: DateTime(2026, 8, 17),
          interval: 'FIVE_MINUTE',
          timeframeLabel: '5m',
        ),
        throwsA(isA<DioException>()),
      );
      expect(adapter.callCount, 1);
    });

    test('does NOT retry a 401', () async {
      final adapter = _ScriptedAdapter([
        const _ScriptedResponse(401),
      ]);
      final repo = MarketDataRepository(_dioWithAdapter(adapter));

      await expectLater(
        repo.getHistoricalPrices(
          symbol: 'BINANCE:BTCUSD',
          start: DateTime(2026, 8, 15),
          end: DateTime(2026, 8, 17),
          interval: 'FIVE_MINUTE',
          timeframeLabel: '5m',
        ),
        throwsA(isA<DioException>()),
      );
      expect(adapter.callCount, 1);
    });
  });
}

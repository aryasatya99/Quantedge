// M22 Phase 2/3 regression: the frontend BTCUSD canonical-symbol trace
// (M21 audit) found that MarketDataRepository.searchSymbol() parses
// search results via SymbolSearchResult.fromJson with NO transformation
// of the `symbol` field, and SearchSymbolDialog displays and forwards
// `result.symbol` verbatim (no stripping, no aliasing, no "BINANCE:" ->
// "" normalization for the value actually sent onward). This test locks
// that pipeline in directly against MarketDataRepository: whatever
// symbol string the backend /market-data/search endpoint returns is
// EXACTLY the string that reaches the caller -- there is no code path
// anywhere in this repository (backend or Flutter) that would turn a
// real "BINANCE:BTCUSDT" result into a displayed/forwarded "BTCUSD".

import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/data/market_data_repository.dart';

class _StaticAdapter implements HttpClientAdapter {
  _StaticAdapter(this.body);

  final List<dynamic> body;

  @override
  void close({bool force = false}) {}

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    return ResponseBody.fromString(
      json.encode(body),
      200,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }
}

void main() {
  test('searchSymbol preserves the exact canonical symbol string from the backend, unmodified', () async {
    final dio = Dio()
      ..httpClientAdapter = _StaticAdapter([
        {
          'symbol': 'BINANCE:BTCUSDT',
          'description': 'Binance BTC/USDT',
          'type': 'Crypto',
        },
      ]);
    final repository = MarketDataRepository(dio);

    final results = await repository.searchSymbol('BTC');

    expect(results, hasLength(1));
    // The symbol that will be DISPLAYED (SearchSymbolDialog's ListTile
    // title) and the symbol that will be SENT onward (watchlist add /
    // historical fetch / WebSocket subscribe) are the SAME field --
    // this is that exact value, verbatim from the backend response.
    expect(results.first.symbol, 'BINANCE:BTCUSDT');
    expect(results.first.symbol, isNot('BTCUSD'));
    expect(results.first.symbol, isNot('BINANCE:BTCUSD'));
  });

  test('a bare BTCUSD string never appears in parsed search results unless the backend literally sent it',
      () async {
    // Even if the backend response happened to contain other USD-quoted
    // crypto variants alongside the real USDT pair, parsing must not
    // fabricate or substitute a "BTCUSD" (no T) entry -- fromJson is a
    // pure passthrough of whatever `symbol` string was received.
    final dio = Dio()
      ..httpClientAdapter = _StaticAdapter([
        {'symbol': 'BINANCE:BTCUSDT', 'description': 'Binance BTC/USDT', 'type': 'Crypto'},
        {'symbol': 'BINANCE:BTCBUSD', 'description': 'Binance BTC/BUSD', 'type': 'Crypto'},
      ]);
    final repository = MarketDataRepository(dio);

    final results = await repository.searchSymbol('BTC');
    final symbols = results.map((r) => r.symbol).toSet();

    expect(symbols, {'BINANCE:BTCUSDT', 'BINANCE:BTCBUSD'});
    expect(symbols.contains('BTCUSD'), isFalse);
    expect(symbols.contains('BINANCE:BTCUSD'), isFalse);
  });
}

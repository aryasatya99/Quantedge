import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/price_bar.dart';
import '../domain/quote.dart';
import '../domain/symbol_search_result.dart';
import '../domain/watchlist_item.dart';

/// HTTP status codes treated as TRANSIENT upstream/gateway failures
/// (worth retrying) -- never applied to 4xx, which mean the request
/// itself is wrong and retrying would just repeat the same failure.
const Set<int> _kRetryableStatusCodes = {502, 503, 504};

/// Max number of RETRIES (not total attempts) for a retryable failure
/// -- i.e. up to 4 total attempts: 1 initial + 3 retries.
const int _kMaxHistoricalRetries = 3;

class MarketDataRepository {
  final Dio _dio;

  MarketDataRepository(this._dio);

  Future<Quote> getQuote(String symbol) async {
    final response =
        await _dio.get('${AppConstants.baseUrl}/market-data/quote/$symbol');
    return Quote.fromJson(response.data as Map<String, dynamic>);
  }

  Future<List<SymbolSearchResult>> searchSymbol(String query) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/market-data/search',
      queryParameters: {'q': query},
    );
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map(
            (json) => SymbolSearchResult.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  /// GET /market-data/historical -- endpoint publik yang sudah ada
  /// (dipakai backend untuk research/backtesting), belum pernah
  /// dikonsumsi Flutter sebelumnya. Ditambahkan di sini (bukan client
  /// API baru) untuk chart harga historis & 52-week range Markets.
  ///
  /// [timeframeLabel] adalah label display saja (mis. "1m", "5m", "1D"
  /// -- lihat `ChartTimeframe.wsTimeframe`), dipakai HANYA untuk log
  /// debug supaya baris log gampang dikorelasikan dengan timeframe yang
  /// dipilih user; tidak memengaruhi request. Fallback ke [interval]
  /// (mis. "DAILY") kalau caller tidak menyediakannya.
  ///
  /// 502/503/504 dari upstream (gateway/vendor) DICOBA ULANG otomatis
  /// (exponential backoff: 500ms/1000ms/2000ms, maks 3x retry -- total
  /// 4 percobaan) karena itu kegagalan transient, BUKAN request yang
  /// salah. 4xx (400/401/403/404/dst) TIDAK PERNAH di-retry -- retry
  /// tidak akan mengubah hasil untuk error semacam itu.
  Future<HistoricalPrices> getHistoricalPrices({
    required String symbol,
    required DateTime start,
    required DateTime end,
    String interval = 'DAILY',
    String? timeframeLabel,
  }) async {
    String formatDate(DateTime d) =>
        '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

    final tf = timeframeLabel ?? interval;
    final url = '${AppConstants.baseUrl}/market-data/historical';
    final params = {
      'symbol': symbol,
      'start': formatDate(start),
      'end': formatDate(end),
      'interval': interval,
    };

    for (var attempt = 0; attempt <= _kMaxHistoricalRetries; attempt++) {
      debugPrint('[HistoricalPrices] REQUEST\n'
          'symbol=$symbol\n'
          'timeframe=$tf\n'
          'url=$url\n'
          'params=$params');
      try {
        final response = await _dio.get(url, queryParameters: params);
        final data = response.data as Map<String, dynamic>;
        final barsCount = (data['bars'] as List?)?.length;
        debugPrint('[HistoricalPrices] RESPONSE\n'
            'symbol=$symbol\n'
            'timeframe=$tf\n'
            'status=${response.statusCode}\n'
            'bars=$barsCount');
        return HistoricalPrices.fromJson(data);
      } on DioException catch (e) {
        final status = e.response?.statusCode;
        debugPrint('[HistoricalPrices] ERROR\n'
            'symbol=$symbol\n'
            'timeframe=$tf\n'
            'status=$status\n'
            'message=${e.message}\n'
            'uri=${e.requestOptions.uri}');

        final retryable =
            status != null && _kRetryableStatusCodes.contains(status);
        if (!retryable || attempt == _kMaxHistoricalRetries) {
          rethrow;
        }

        final delayMs = 500 * (1 << attempt);
        debugPrint('[HistoricalPrices] RETRY\n'
            'symbol=$symbol\n'
            'timeframe=$tf\n'
            'attempt=${attempt + 1}/$_kMaxHistoricalRetries\n'
            'status=$status\n'
            'delay=${delayMs}ms');
        await Future.delayed(Duration(milliseconds: delayMs));
      }
    }
    // Unreachable: the loop always returns or rethrows.
    throw StateError('getHistoricalPrices: retry loop exited without a result');
  }

  Future<List<WatchlistItem>> getWatchlist() async {
    final response = await _dio.get('${AppConstants.baseUrl}/watchlist/items');
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => WatchlistItem.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  Future<WatchlistItem> addToWatchlist(String symbol) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/watchlist/items',
      data: {'symbol': symbol},
    );
    return WatchlistItem.fromJson(response.data as Map<String, dynamic>);
  }

  Future<void> removeFromWatchlist(String itemId) async {
    await _dio.delete('${AppConstants.baseUrl}/watchlist/items/$itemId');
  }
}

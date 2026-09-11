import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/constants/app_constants.dart';
import '../../../../core/network/dio_provider.dart';
import '../../data/market_data_repository.dart';
import '../../data/market_data_websocket_service.dart';
import '../../domain/live_candle.dart';
import '../../domain/live_trade.dart';
import '../../domain/price_bar.dart';
import '../../domain/quote.dart';
import '../../domain/watchlist_item.dart';

final marketDataRepositoryProvider = Provider<MarketDataRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return MarketDataRepository(dio);
});

final marketDataWsServiceProvider = Provider<MarketDataWebSocketService>((ref) {
  final service = MarketDataWebSocketService();
  ref.onDispose(() => service.disconnect());
  return service;
});

final quoteProvider = FutureProvider.family<Quote, String>((ref, symbol) async {
  final repository = ref.watch(marketDataRepositoryProvider);
  return repository.getQuote(symbol);
});

/// Lookback duration per timeframe, dipakai untuk menghitung `start`
/// dari `end = DateTime.now()`.
///
/// PENTING (root cause bug "1m blank"): backend GET
/// /market-data/historical hanya menerima `start`/`end` bergranularitas
/// TANGGAL (`date`, bukan `datetime` -- lihat
/// `market_data_router.py::get_historical_prices`), jadi
/// `MarketDataRepository.getHistoricalPrices` MEMBUANG jam/menit dari
/// `start`/`end` sebelum dikirim (`formatDate`). Timeframe manapun yang
/// lookback-nya < 24 jam berisiko `start` dan `end` jatuh di TANGGAL
/// KALENDER YANG SAMA setelah dibulatkan -- vendor lalu diminta bar
/// intraday untuk SATU hari kalender saja, yang seringkali kosong kalau
/// hari itu belum ada sesi trading berjalan (mis. sebelum market open).
/// 1m sebelumnya memakai lookback 6 jam -- SATU-SATUNYA timeframe di
/// bawah 24 jam -- sehingga (dibuktikan lewat perhitungan
/// `now - Duration(hours: 6)` untuk setiap menit dalam sehari) ~75% dari
/// waktu dalam sehari membuat `start`/`end` collapse ke tanggal yang
/// sama; SEMUA timeframe lain (>= 2 hari) tidak pernah mengalami ini.
/// Lookback 1m sekarang >24 jam (30 jam) supaya `start`/`end` SELALU
/// beda tanggal kalender, sama seperti timeframe lain yang sudah benar.
Duration historicalLookbackFor(ChartTimeframe timeframe) => switch (timeframe) {
      ChartTimeframe.oneMinute => const Duration(hours: 30),
      ChartTimeframe.fiveMinute => const Duration(days: 2),
      ChartTimeframe.fifteenMinute => const Duration(days: 5),
      ChartTimeframe.thirtyMinute => const Duration(days: 10),
      ChartTimeframe.oneHour => const Duration(days: 20),
      ChartTimeframe.fourHour => const Duration(days: 60),
      ChartTimeframe.daily => const Duration(days: 365),
    };

/// Historical OHLCV bars untuk satu (symbol, timeframe) -- REST GET
/// /market-data/historical, endpoint publik yang sudah ada. Rentang
/// tanggal disesuaikan per timeframe supaya jumlah candle yang diminta
/// tetap wajar (mis. 1 tahun untuk 1D, tapi cuma beberapa hari untuk 1m).
final historicalPricesProvider = FutureProvider.family<HistoricalPrices,
    (String symbol, ChartTimeframe timeframe)>((ref, args) async {
  final (symbol, timeframe) = args;
  final repository = ref.watch(marketDataRepositoryProvider);
  final end = DateTime.now();
  final start = end.subtract(historicalLookbackFor(timeframe));
  debugPrint('[HistoricalPrices] FETCH START\n'
      'symbol=$symbol\n'
      'timeframe=${timeframe.wsTimeframe}');
  try {
    final result = await repository.getHistoricalPrices(
      symbol: symbol,
      start: start,
      end: end,
      interval: timeframe.apiInterval,
      timeframeLabel: timeframe.wsTimeframe,
    );
    debugPrint('[HistoricalPrices] FETCH RESULT\n'
        'symbol=$symbol\n'
        'timeframe=${timeframe.wsTimeframe}\n'
        'bars=${result.bars.length}');
    return result;
  } catch (e) {
    debugPrint('[HistoricalPrices] FETCH RESULT\n'
        'symbol=$symbol\n'
        'timeframe=${timeframe.wsTimeframe}\n'
        'bars=FAILED ($e)');
    rethrow;
  }
});

final liveTradeStreamProvider =
    StreamProvider.family<LiveTrade, String>((ref, symbol) {
  final service = ref.watch(marketDataWsServiceProvider);
  final stream = service.connect('${AppConstants.wsBaseUrl}/market-data/ws');
  service.subscribe(symbol);

  ref.onDispose(() => service.unsubscribe(symbol));

  // Step 2 of the realtime chain: "state updated" -- StreamProvider
  // re-emits AsyncValue.data IMMEDIATELY for every matching event (no
  // buffering/debounce operator in this chain), which is what triggers
  // every `ref.watch(liveTradeStreamProvider(...))` consumer to rebuild.
  return stream.where((trade) => trade.symbol == symbol).map((trade) {
    // Debug-only: this `.map` runs once per listener on the broadcast
    // trade stream, so an ungated print here spams release logs and
    // makes a single event look like a double emission. The stream
    // value itself is unchanged; Riverpod still emits it once.
    if (kDebugMode) {
      debugPrint('[LiveTradeState] symbol=$symbol price=${trade.price} '
          't=${trade.timestamp} -- emitting to watchers now');
    }
    return trade;
  });
});

/// Candle live untuk satu (symbol, timeframe) -- HANYA event yang
/// dibangun backend (`LiveCandleAggregator`) dari trade REAL, lihat
/// LiveCandle. Reuse koneksi WebSocket bersama yang sama dengan trade.
final liveCandleStreamProvider = StreamProvider.family<LiveCandle,
    (String symbol, ChartTimeframe timeframe)>((ref, args) {
  final (symbol, timeframe) = args;
  final service = ref.watch(marketDataWsServiceProvider);
  service.connect('${AppConstants.wsBaseUrl}/market-data/ws');
  final stream =
      service.candleStream('${AppConstants.wsBaseUrl}/market-data/ws');
  service.subscribeCandles(symbol, timeframe.wsTimeframe);

  ref.onDispose(
      () => service.unsubscribeCandles(symbol, timeframe.wsTimeframe));

  // Step 2 of the realtime chain: "state updated" -- same immediate,
  // unbuffered emission as liveTradeStreamProvider above.
  return stream
      .where((candle) =>
          candle.symbol == symbol && candle.timeframe == timeframe.wsTimeframe)
      .map((candle) {
    if (kDebugMode) {
      debugPrint(
          '[LiveCandleState] symbol=$symbol timeframe=${timeframe.wsTimeframe} '
          'o=${candle.open} h=${candle.high} l=${candle.low} c=${candle.close} '
          'closed=${candle.closed} -- emitting to watchers now');
    }
    return candle;
  });
});

/// Error protokol WebSocket untuk satu symbol (mis. UNSUPPORTED_MARKET
/// untuk IDX) -- dipakai supaya UI bisa jujur menampilkan UNAVAILABLE
/// alih-alih diam saja saat server menolak subscribe.
final marketDataWsErrorProvider =
    StreamProvider.family<MarketDataWsError, String>((ref, symbol) {
  final service = ref.watch(marketDataWsServiceProvider);
  final stream =
      service.errorStream('${AppConstants.wsBaseUrl}/market-data/ws');
  return stream.where((error) => error.symbol == symbol);
});

final watchlistProvider =
    AsyncNotifierProvider<WatchlistNotifier, List<WatchlistItem>>(
        WatchlistNotifier.new);

class WatchlistNotifier extends AsyncNotifier<List<WatchlistItem>> {
  @override
  Future<List<WatchlistItem>> build() async {
    final repository = ref.watch(marketDataRepositoryProvider);
    return repository.getWatchlist();
  }

  Future<void> addSymbol(String symbol) async {
    final repository = ref.read(marketDataRepositoryProvider);
    await repository.addToWatchlist(symbol);
    ref.invalidateSelf();
    await future;
  }

  Future<void> removeItem(String itemId) async {
    final repository = ref.read(marketDataRepositoryProvider);
    await repository.removeFromWatchlist(itemId);
    ref.invalidateSelf();
    await future;
  }
}

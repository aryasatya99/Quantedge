// Widget tests: MarketsPage
//
// Memverifikasi: discovery empty state (tidak preload symbol apa pun),
// search sukses/kosong/error, quote rendering, historical chart data,
// historical-data error, 52W calculated range, dan live price update --
// menggunakan fake repository/WS service (tanpa jaringan sungguhan).

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/data/market_data_repository.dart';
import 'package:quantedge_app/features/market_data/data/market_data_websocket_service.dart';
import 'package:quantedge_app/features/market_data/domain/live_trade.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';
import 'package:quantedge_app/features/market_data/domain/quote.dart';
import 'package:quantedge_app/features/market_data/domain/symbol_search_result.dart';
import 'package:quantedge_app/features/market_data/presentation/providers/market_data_provider.dart';
import 'package:quantedge_app/features/markets/presentation/pages/markets_page.dart';

class _FakeMarketDataRepository extends MarketDataRepository {
  _FakeMarketDataRepository({
    this.searchResults = const [],
    this.searchShouldThrow = false,
    this.quote,
    this.quoteShouldThrow = false,
    this.historicalBars,
    this.historicalShouldThrow = false,
  }) : super(Dio());

  final List<SymbolSearchResult> searchResults;
  final bool searchShouldThrow;
  final Quote? quote;
  final bool quoteShouldThrow;
  final List<PriceBar>? historicalBars;
  final bool historicalShouldThrow;

  @override
  Future<List<SymbolSearchResult>> searchSymbol(String query) async {
    if (searchShouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'search failed');
    }
    return searchResults;
  }

  @override
  Future<Quote> getQuote(String symbol) async {
    if (quoteShouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'quote failed');
    }
    return quote ?? _sampleQuote(symbol);
  }

  @override
  Future<HistoricalPrices> getHistoricalPrices({
    required String symbol,
    required DateTime start,
    required DateTime end,
    String interval = 'DAILY',
    String? timeframeLabel,
  }) async {
    if (historicalShouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''),
          message: 'historical failed');
    }
    return HistoricalPrices(
        symbol: symbol, interval: 'DAILY', bars: historicalBars ?? []);
  }
}

class _FakeMarketDataWebSocketService extends MarketDataWebSocketService {
  _FakeMarketDataWebSocketService({Stream<LiveTrade>? stream})
      : _stream = stream ?? const Stream.empty();
  final Stream<LiveTrade> _stream;

  @override
  Stream<LiveTrade> connect(String wsUrl) => _stream;
}

Quote _sampleQuote(String symbol) {
  return Quote(
    symbol: symbol,
    currentPrice: 150.0,
    change: 2.5,
    percentChange: 1.69,
    isUp: true,
    openPriceToday: 148.0,
    highPriceToday: 151.0,
    lowPriceToday: 147.0,
    previousClose: 147.5,
    timestamp: DateTime.utc(2026, 1, 1, 14, 30),
  );
}

List<PriceBar> _sampleBars() {
  return [
    PriceBar(
        date: DateTime(2025, 6, 1),
        open: 100,
        high: 110,
        low: 95,
        close: 105,
        adjustedClose: 105,
        volume: 1000),
    PriceBar(
        date: DateTime(2025, 9, 1),
        open: 105,
        high: 160,
        low: 100,
        close: 155,
        adjustedClose: 155,
        volume: 1200),
    PriceBar(
        date: DateTime(2026, 1, 1),
        open: 155,
        high: 158,
        low: 90,
        close: 150,
        adjustedClose: 150,
        volume: 900),
  ];
}

Future<void> _pumpPage(
  WidgetTester tester, {
  required MarketDataRepository repository,
  Stream<LiveTrade>? liveTradeStream,
}) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        marketDataRepositoryProvider.overrideWithValue(repository),
        marketDataWsServiceProvider.overrideWithValue(
            _FakeMarketDataWebSocketService(stream: liveTradeStream)),
      ],
      child: const MaterialApp(home: Scaffold(body: MarketsPage())),
    ),
  );
}

void main() {
  group('MarketsPage', () {
    testWidgets(
        'shows an intentional discovery empty state, not a preloaded symbol list',
        (tester) async {
      await _pumpPage(tester, repository: _FakeMarketDataRepository());
      await tester.pump();

      expect(
          find.text('Search for a symbol to view market data.'), findsWidgets);
      expect(find.byKey(const Key('marketsResultsListView')), findsNothing);
    });

    testWidgets('search success shows matching real symbols', (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();

      expect(find.byKey(const ValueKey('marketsSearchResult_AAPL')),
          findsOneWidget);
      expect(find.text('Apple Inc'), findsOneWidget);
    });

    testWidgets('search with no matches shows an explicit empty result message',
        (tester) async {
      await _pumpPage(tester,
          repository: _FakeMarketDataRepository(searchResults: const []));

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'ZZZZZ');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();

      expect(find.text('No symbols found for this search.'), findsOneWidget);
    });

    testWidgets('search error shows an explicit error message', (tester) async {
      await _pumpPage(tester,
          repository: _FakeMarketDataRepository(searchShouldThrow: true));

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();

      expect(find.textContaining('Search failed'), findsOneWidget);
    });

    testWidgets('selecting a symbol renders real quote fields', (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalBars: _sampleBars(),
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();

      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      expect(find.text('\$150.00'), findsWidgets);
      expect(find.text('\$148.00'), findsOneWidget); // Open
      expect(find.text('\$151.00'), findsOneWidget); // High
      expect(find.text('\$147.00'), findsOneWidget); // Low
      expect(find.text('\$147.50'), findsOneWidget); // Previous Close
    });

    testWidgets(
        'quote load failure shows an explicit unavailable message, not fake numbers',
        (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quoteShouldThrow: true,
          historicalBars: _sampleBars(),
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      expect(find.textContaining('Unable to load quote'), findsOneWidget);
    });

    testWidgets('historical chart renders from real bars', (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalBars: _sampleBars(),
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      expect(find.text('Price Chart'), findsOneWidget);
      expect(find.text('No historical data available.'), findsNothing);
    });

    testWidgets('historical-data error shows an explicit unavailable message',
        (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalShouldThrow: true,
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      expect(find.textContaining('Unable to load historical prices'),
          findsOneWidget);
      expect(find.text('Unavailable -- historical data failed to load.'),
          findsOneWidget);
    });

    testWidgets('52W range is labeled as calculated and derived from real bars',
        (tester) async {
      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalBars: _sampleBars(),
        ),
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      expect(find.text('52W Range (calculated)'), findsOneWidget);
      // Low/high computed from _sampleBars() closes: 105, 155, 150.
      expect(find.text('\$105.00'), findsOneWidget);
      expect(find.text('\$155.00'), findsOneWidget);
    });

    testWidgets(
        'live price stream shows a LIVE badge and overrides the displayed price',
        (tester) async {
      final controller = StreamController<LiveTrade>();
      addTearDown(controller.close);

      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalBars: _sampleBars(),
        ),
        liveTradeStream: controller.stream,
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      controller.add(LiveTrade(
          symbol: 'AAPL',
          price: 999.99,
          volume: 10,
          timestamp: DateTime.now()));
      await tester.pump();

      expect(find.text('LIVE'), findsOneWidget);
      expect(find.text('\$999.99'), findsOneWidget);
    });

    testWidgets(
        'a stale trade (older than liveStaleAfter) shows DELAYED, never '
        'a stuck LIVE badge just because the stream connected once',
        (tester) async {
      final controller = StreamController<LiveTrade>();
      addTearDown(controller.close);

      await _pumpPage(
        tester,
        repository: _FakeMarketDataRepository(
          searchResults: const [
            SymbolSearchResult(
                symbol: 'AAPL', description: 'Apple Inc', type: 'Common Stock'),
          ],
          quote: _sampleQuote('AAPL'),
          historicalBars: _sampleBars(),
        ),
        liveTradeStream: controller.stream,
      );

      await tester.enterText(
          find.byKey(const Key('marketsSearchField')), 'AAPL');
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('marketsSearchResult_AAPL')));
      await tester.pump();
      await tester.pump();

      controller.add(LiveTrade(
        symbol: 'AAPL',
        price: 999.99,
        volume: 10,
        timestamp: DateTime.now().subtract(const Duration(minutes: 5)),
      ));
      await tester.pump();

      expect(find.text('DELAYED'), findsOneWidget);
      expect(find.text('LIVE'), findsNothing);
      // The last real trade price is still shown -- just honestly
      // labeled as not fresh, never hidden or replaced with a fake one.
      expect(find.text('\$999.99'), findsOneWidget);
    });
  });

  group('Markets routing', () {
    testWidgets('sidebar exposes a Markets destination at index 15',
        (tester) async {
      // Covered end-to-end (title + sidebar tile) by
      // test/core/widgets/app_shell_test.dart -- kept here as a
      // Markets-feature-local smoke assertion that the route name/page
      // wiring compiles and mounts standalone.
      await _pumpPage(tester, repository: _FakeMarketDataRepository());
      await tester.pump();

      expect(find.byType(MarketsPage), findsOneWidget);
    });
  });
}

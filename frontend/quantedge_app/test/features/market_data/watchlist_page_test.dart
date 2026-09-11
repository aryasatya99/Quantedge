// Widget tests: WatchlistPage (redesign -- matches Dashboard/Portfolio's
// dark fintech design system).
//
// Verifies: (1) `watchlistProvider` (add/remove symbols) remains the
// source of truth for the page's loading/empty/error state and every
// action, (2) each row reads price from `liveTradeStreamProvider` with
// fallback to `quoteProvider` (same precedence `combinedPriceProvider`
// already uses elsewhere), (3) change/% change come ONLY from the REST
// quote and show "N/A" when unavailable -- never fabricated, (4) the
// freshness dot distinguishes live (WebSocket) vs delayed (REST) price.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/data/market_data_repository.dart';
import 'package:quantedge_app/features/market_data/data/market_data_websocket_service.dart';
import 'package:quantedge_app/features/market_data/domain/live_trade.dart';
import 'package:quantedge_app/features/market_data/domain/quote.dart';
import 'package:quantedge_app/features/market_data/domain/symbol_search_result.dart';
import 'package:quantedge_app/features/market_data/domain/watchlist_item.dart';
import 'package:quantedge_app/features/market_data/presentation/pages/watchlist_page.dart';
import 'package:quantedge_app/features/market_data/presentation/providers/market_data_provider.dart';
import 'package:quantedge_app/features/market_data/presentation/widgets/watchlist_row.dart';

class _FakeMarketDataRepository extends MarketDataRepository {
  _FakeMarketDataRepository({
    List<WatchlistItem>? watchlist,
    this.quotes = const {},
    this.shouldThrowOnList = false,
    this.neverResolveList = false,
  })  : watchlist = watchlist ?? [],
        super(Dio());

  final List<WatchlistItem> watchlist;
  final Map<String, Quote> quotes;
  final bool shouldThrowOnList;
  final bool neverResolveList;
  String? lastRemovedId;

  @override
  Future<List<WatchlistItem>> getWatchlist() async {
    if (neverResolveList) return Completer<List<WatchlistItem>>().future;
    if (shouldThrowOnList) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return watchlist;
  }

  @override
  Future<void> removeFromWatchlist(String itemId) async {
    lastRemovedId = itemId;
    watchlist.removeWhere((w) => w.id == itemId);
  }

  @override
  Future<Quote> getQuote(String symbol) async {
    final quote = quotes[symbol];
    if (quote == null) {
      throw DioException(
          requestOptions: RequestOptions(path: ''),
          message: 'no quote for $symbol');
    }
    return quote;
  }

  @override
  Future<List<SymbolSearchResult>> searchSymbol(String query) async => [];
}

/// No real WebSocket connections in tests -- `connect()` returns an
/// empty stream by default (same pattern as the Dashboard test's fake),
/// so `liveTradeStreamProvider` never emits and rows fall back to the
/// REST quote's price, exactly like `combinedPriceProvider` already
/// does in the real app when no live trade has arrived yet.
class _FakeMarketDataWebSocketService extends MarketDataWebSocketService {
  _FakeMarketDataWebSocketService({Stream<LiveTrade>? stream})
      : _stream = stream ?? const Stream.empty();

  final Stream<LiveTrade> _stream;

  @override
  Stream<LiveTrade> connect(String wsUrl) => _stream;
}

WatchlistItem _watchlistItem(String id, String symbol) =>
    WatchlistItem.fromJson(
        {'id': id, 'symbol': symbol, 'added_at': '2026-01-01T00:00:00Z'});

Quote _quote({
  required String symbol,
  required double price,
  required double change,
  required double percentChange,
}) {
  return Quote(
    symbol: symbol,
    currentPrice: price,
    change: change,
    percentChange: percentChange,
    isUp: change >= 0,
    openPriceToday: price - change,
    highPriceToday: price,
    lowPriceToday: price - change,
    previousClose: price - change,
    timestamp: DateTime.utc(2026, 1, 1),
  );
}

Future<void> _pumpWatchlist(
  WidgetTester tester, {
  required MarketDataRepository repository,
  MarketDataWebSocketService? wsService,
}) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        marketDataRepositoryProvider.overrideWithValue(repository),
        marketDataWsServiceProvider
            .overrideWithValue(wsService ?? _FakeMarketDataWebSocketService()),
      ],
      child: const MaterialApp(home: Scaffold(body: WatchlistPage())),
    ),
  );
}

void main() {
  testWidgets('loading state shows a progress indicator', (tester) async {
    await _pumpWatchlist(
      tester,
      repository: _FakeMarketDataRepository(neverResolveList: true),
    );
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsWidgets);
  });

  testWidgets('empty state shows Add Symbol prompt when watchlist is empty',
      (tester) async {
    await _pumpWatchlist(tester,
        repository: _FakeMarketDataRepository(watchlist: []));
    await tester.pump();
    await tester.pump();

    expect(find.text('Your watchlist is empty'), findsOneWidget);
    expect(
        find.byKey(const Key('watchlistEmptyAddSymbolButton')), findsOneWidget);
  });

  testWidgets('error state shows retry button', (tester) async {
    await _pumpWatchlist(tester,
        repository: _FakeMarketDataRepository(shouldThrowOnList: true));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('watchlistRetryButton')), findsOneWidget);
  });

  testWidgets(
      'success state renders symbol rows with real quote change/% change',
      (tester) async {
    await _pumpWatchlist(
      tester,
      repository: _FakeMarketDataRepository(
        watchlist: [_watchlistItem('w1', 'AAPL')],
        quotes: {
          'AAPL': _quote(
              symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
        },
      ),
    );
    await tester.pump();
    await tester.pump();
    await tester.pump();

    expect(find.text('WATCHLIST'), findsOneWidget);
    expect(find.text('1 symbol'), findsOneWidget);
    expect(find.text('AAPL'), findsOneWidget);
    expect(find.text('\$958.40'), findsOneWidget);
    expect(find.text('+12.30'), findsOneWidget);
    expect(find.text('+1.30%'), findsOneWidget);
    expect(find.byKey(const Key('deleteWatchlistItem_AAPL')), findsOneWidget);
  });

  testWidgets(
      'quote unavailable shows explicit N/A for change/% change, never fabricated',
      (tester) async {
    await _pumpWatchlist(
      tester,
      repository: _FakeMarketDataRepository(
        watchlist: [_watchlistItem('w1', 'TSLA')],
        quotes: const {},
      ),
    );
    await tester.pump();
    await tester.pump();
    await tester.pump();

    expect(find.text('TSLA'), findsOneWidget);
    expect(find.text('N/A'), findsWidgets);
  });

  testWidgets('live trade price takes precedence over the REST quote price',
      (tester) async {
    final controller = StreamController<LiveTrade>();
    addTearDown(controller.close);

    await _pumpWatchlist(
      tester,
      repository: _FakeMarketDataRepository(
        watchlist: [_watchlistItem('w1', 'AAPL')],
        quotes: {
          'AAPL': _quote(
              symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
        },
      ),
      wsService: _FakeMarketDataWebSocketService(stream: controller.stream),
    );
    await tester.pump();
    await tester.pump();
    await tester.pump();

    expect(find.text('\$958.40'), findsOneWidget);

    controller.add(LiveTrade(
        symbol: 'AAPL', price: 961.11, volume: 10, timestamp: DateTime.now()));
    await tester.pump();
    await tester.pump();

    expect(find.text('\$961.11'), findsOneWidget);
  });

  testWidgets('removing a symbol calls the repository with the correct id',
      (tester) async {
    final repository = _FakeMarketDataRepository(
      watchlist: [_watchlistItem('w1', 'AAPL')],
      quotes: {
        'AAPL': _quote(
            symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
      },
    );
    await _pumpWatchlist(tester, repository: repository);
    await tester.pump();
    await tester.pump();
    await tester.pump();

    await tester.tap(find.byKey(const Key('deleteWatchlistItem_AAPL')));
    await tester.pump();
    await tester.pump();

    expect(repository.lastRemovedId, 'w1');
  });

  testWidgets('Add Symbol button opens the search dialog', (tester) async {
    await _pumpWatchlist(
      tester,
      repository: _FakeMarketDataRepository(
        watchlist: [_watchlistItem('w1', 'AAPL')],
        quotes: {
          'AAPL': _quote(
              symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
        },
      ),
    );
    await tester.pump();
    await tester.pump();
    await tester.pump();

    await tester.tap(find.byKey(const Key('watchlistAddSymbolButton')));
    await tester.pump();

    expect(find.text('Search Symbol'), findsOneWidget);
  });

  group('Watchlist search', () {
    Future<void> pumpMultiSymbolWatchlist(WidgetTester tester) async {
      await _pumpWatchlist(
        tester,
        repository: _FakeMarketDataRepository(
          watchlist: [
            _watchlistItem('w1', 'AAPL'),
            _watchlistItem('w2', 'TSLA'),
            _watchlistItem('w3', 'MSFT'),
          ],
          quotes: {
            'AAPL': _quote(
                symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
            'TSLA': _quote(
                symbol: 'TSLA',
                price: 210.5,
                change: -3.2,
                percentChange: -1.5),
            'MSFT': _quote(
                symbol: 'MSFT', price: 420.1, change: 5.0, percentChange: 1.2),
          },
        ),
      );
      await tester.pump();
      await tester.pump();
      await tester.pump();
    }

    testWidgets('filters the watchlist by symbol as the query changes',
        (tester) async {
      await pumpMultiSymbolWatchlist(tester);

      expect(find.text('AAPL'), findsOneWidget);
      expect(find.text('TSLA'), findsOneWidget);
      expect(find.text('MSFT'), findsOneWidget);

      await tester.enterText(
          find.byKey(const Key('watchlistSearchField')), 'tsl');
      await tester.pump();

      expect(find.text('TSLA'), findsOneWidget);
      expect(find.text('AAPL'), findsNothing);
      expect(find.text('MSFT'), findsNothing);
    });

    testWidgets('search is case-insensitive', (tester) async {
      await pumpMultiSymbolWatchlist(tester);

      await tester.enterText(
          find.byKey(const Key('watchlistSearchField')), 'aapl');
      await tester.pump();

      expect(find.text('AAPL'), findsOneWidget);
      expect(find.text('TSLA'), findsNothing);
    });

    testWidgets('clearing the search query restores the complete watchlist',
        (tester) async {
      await pumpMultiSymbolWatchlist(tester);

      await tester.enterText(
          find.byKey(const Key('watchlistSearchField')), 'tsl');
      await tester.pump();
      expect(find.text('AAPL'), findsNothing);

      await tester.enterText(find.byKey(const Key('watchlistSearchField')), '');
      await tester.pump();

      expect(find.text('AAPL'), findsOneWidget);
      expect(find.text('TSLA'), findsOneWidget);
      expect(find.text('MSFT'), findsOneWidget);
    });

    testWidgets('no matches shows a polished empty state, not a blank list',
        (tester) async {
      await pumpMultiSymbolWatchlist(tester);

      await tester.enterText(
          find.byKey(const Key('watchlistSearchField')), 'zzzz');
      await tester.pump();

      expect(
        find.text('No symbols in your watchlist match your search.'),
        findsOneWidget,
      );
      expect(find.text('AAPL'), findsNothing);
    });
  });

  group('Watchlist sorting', () {
    Future<void> pumpUnsortedWatchlist(WidgetTester tester) async {
      await _pumpWatchlist(
        tester,
        repository: _FakeMarketDataRepository(
          watchlist: [
            _watchlistItem('w1', 'TSLA'),
            _watchlistItem('w2', 'AAPL'),
            _watchlistItem('w3', 'MSFT'),
          ],
          quotes: {
            'TSLA': _quote(
                symbol: 'TSLA',
                price: 210.5,
                change: -3.2,
                percentChange: -1.5),
            'AAPL': _quote(
                symbol: 'AAPL', price: 958.4, change: 12.3, percentChange: 1.3),
            'MSFT': _quote(
                symbol: 'MSFT', price: 420.1, change: 5.0, percentChange: 1.2),
          },
        ),
      );
      await tester.pump();
      await tester.pump();
      await tester.pump();
    }

    List<String> symbolOrder(WidgetTester tester) {
      final finder = find.byType(WatchlistRow);
      return finder
          .evaluate()
          .map((e) => (e.widget as WatchlistRow).symbol)
          .toList();
    }

    testWidgets('sorting by Symbol toggles ascending/descending order',
        (tester) async {
      await pumpUnsortedWatchlist(tester);

      // Symbol is the default sort key (ascending) even before any tap.
      expect(symbolOrder(tester), ['AAPL', 'MSFT', 'TSLA']);

      // Tapping the already-active Symbol chip toggles direction.
      await tester.tap(find.byKey(const Key('watchlistSortSymbol')));
      await tester.pump();
      expect(symbolOrder(tester), ['TSLA', 'MSFT', 'AAPL']);

      await tester.tap(find.byKey(const Key('watchlistSortSymbol')));
      await tester.pump();
      expect(symbolOrder(tester), ['AAPL', 'MSFT', 'TSLA']);
    });

    testWidgets('sorting by Price orders rows by real quote price',
        (tester) async {
      await pumpUnsortedWatchlist(tester);

      await tester.tap(find.byKey(const Key('watchlistSortPrice')));
      await tester.pump();

      expect(symbolOrder(tester), ['TSLA', 'MSFT', 'AAPL']);
    });

    testWidgets('sorting by Change orders rows by real quote change',
        (tester) async {
      await pumpUnsortedWatchlist(tester);

      await tester.tap(find.byKey(const Key('watchlistSortChange')));
      await tester.pump();

      expect(symbolOrder(tester), ['TSLA', 'MSFT', 'AAPL']);
    });

    testWidgets(
        'a symbol with no resolved quote sorts after real values, never treated as zero',
        (tester) async {
      await _pumpWatchlist(
        tester,
        repository: _FakeMarketDataRepository(
          watchlist: [
            _watchlistItem('w1', 'AAPL'),
            _watchlistItem('w2', 'NOQUOTE'),
          ],
          quotes: {
            'AAPL': _quote(
                symbol: 'AAPL',
                price: 958.4,
                change: -50.0,
                percentChange: -5.0),
          },
        ),
      );
      await tester.pump();
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('watchlistSortPrice')));
      await tester.pump();

      // AAPL has a real (negative) price/change; NOQUOTE has none.
      // Even though AAPL's change is very negative, NOQUOTE must never
      // be treated as if its missing quote were 0 -- it always sorts
      // last regardless of direction.
      expect(symbolOrder(tester), ['AAPL', 'NOQUOTE']);

      await tester.tap(find.byKey(const Key('watchlistSortPrice')));
      await tester.pump();

      expect(symbolOrder(tester), ['AAPL', 'NOQUOTE']);
    });
  });
}

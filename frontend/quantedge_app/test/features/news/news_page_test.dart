// Widget tests: NewsPage
//
// Memverifikasi state machine (initial/loading/success/empty/error),
// rendering artikel, search, filter kategori/simbol, refresh, dan detail
// sheet -- menggunakan fake repository (tanpa jaringan sungguhan),
// mengikuti pola yang sama dengan
// test/features/economic_calendar/economic_calendar_page_test.dart.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/news/data/news_repository.dart';
import 'package:quantedge_app/features/news/domain/news_article.dart';
import 'package:quantedge_app/features/news/presentation/pages/news_page.dart'
    as page;
import 'package:quantedge_app/features/news/presentation/providers/news_provider.dart';
import 'package:quantedge_app/features/news/presentation/widgets/news_detail_sheet.dart';

class _FakeNewsRepository extends NewsRepository {
  _FakeNewsRepository({
    this.articles = const [],
    this.shouldThrow = false,
    this.neverResolve = false,
  }) : super(Dio());

  final List<NewsArticle> articles;
  final bool shouldThrow;
  final bool neverResolve;

  String? lastSymbol;
  String? lastCategory;
  String? lastSource;
  String? lastSearch;
  int callCount = 0;

  @override
  Future<NewsPage> getNews({
    String? symbol,
    String? category,
    String? source,
    String? search,
    DateTime? from,
    DateTime? to,
    int page = 1,
    int pageSize = 20,
  }) async {
    callCount++;
    lastSymbol = symbol;
    lastCategory = category;
    lastSource = source;
    lastSearch = search;

    if (neverResolve) {
      return Completer<NewsPage>().future;
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return NewsPage(
      articles: articles,
      page: page,
      pageSize: pageSize,
      total: articles.length,
      totalPages: 1,
    );
  }
}

NewsArticle _sampleArticle({
  String id = 'news-1',
  String headline = 'Fed Holds Rates Steady',
  String summary = 'The Federal Reserve kept interest rates unchanged.',
  String source = 'Reuters',
  String category = 'Central Banks',
  List<String> symbols = const ['AAPL'],
  String? articleUrl,
}) {
  return NewsArticle(
    id: id,
    headline: headline,
    summary: summary,
    source: source,
    publishedAt: DateTime.now(),
    category: category,
    symbols: symbols,
    imageUrl: null,
    articleUrl: articleUrl,
  );
}

Future<void> _pumpPage(WidgetTester tester, NewsRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [newsRepositoryProvider.overrideWithValue(repository)],
      // NewsPage no longer renders its own Scaffold/AppBar (redesign --
      // AppShell's topbar already shows the page title, same as
      // Dashboard/Portfolio/Reports), so the test provides one directly.
      child: const MaterialApp(home: Scaffold(body: page.NewsPage())),
    ),
  );
}

void main() {
  group('NewsPage', () {
    testWidgets('loading state shows a progress indicator', (tester) async {
      final repository = _FakeNewsRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });

    testWidgets('successful state renders article cards', (tester) async {
      final repository = _FakeNewsRepository(articles: [_sampleArticle()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Fed Holds Rates Steady'), findsOneWidget);
      expect(find.textContaining('Reuters · '), findsOneWidget);
    });

    testWidgets('empty state shows empty message, not an error',
        (tester) async {
      final repository = _FakeNewsRepository(articles: const []);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(
        find.text('No news articles found for the selected filters.'),
        findsOneWidget,
      );
      expect(find.text('Unable to load news.'), findsNothing);
    });

    testWidgets('error state shows retry button and retry re-fetches',
        (tester) async {
      final repository = _FakeNewsRepository(shouldThrow: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Unable to load news.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.callCount;
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBeforeRetry + 1);
    });

    testWidgets('tapping an article opens the detail sheet with full fields',
        (tester) async {
      final repository = _FakeNewsRepository(
        articles: [_sampleArticle(articleUrl: 'https://example.com/article')],
      );

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.text('Fed Holds Rates Steady'));
      await tester.pumpAndSettle();

      final sheet = find.byType(NewsDetailSheet);
      expect(sheet, findsOneWidget);
      expect(
        find.descendant(
          of: sheet,
          matching:
              find.text('The Federal Reserve kept interest rates unchanged.'),
        ),
        findsOneWidget,
      );
      expect(find.descendant(of: sheet, matching: find.text('Source Link')),
          findsOneWidget);
      expect(
        find.descendant(
            of: sheet, matching: find.text('https://example.com/article')),
        findsOneWidget,
      );
    });

    testWidgets('search bar submission forwards the query to the repository',
        (tester) async {
      final repository = _FakeNewsRepository(articles: [_sampleArticle()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.enterText(
          find.byKey(const Key('newsSearchField')), 'inflation');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pump();
      await tester.pump();

      expect(repository.lastSearch, 'inflation');
    });

    testWidgets('refresh button re-fetches with last-used filters',
        (tester) async {
      final repository = _FakeNewsRepository(articles: [_sampleArticle()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      final callCountBefore = repository.callCount;
      await tester.tap(find.byTooltip('Refresh'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBefore + 1);
    });

    testWidgets('category filter selection is forwarded to the repository',
        (tester) async {
      final repository = _FakeNewsRepository(articles: [_sampleArticle()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('categoryFilterDropdown')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
          find.widgetWithText(MenuItemButton, 'Technology').last);
      await tester.tap(find.widgetWithText(MenuItemButton, 'Technology').last,
          warnIfMissed: false);
      await tester.pumpAndSettle();

      expect(repository.lastCategory, 'Technology');
    });

    testWidgets('symbol filter selection is forwarded to the repository',
        (tester) async {
      final repository = _FakeNewsRepository(articles: [_sampleArticle()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('symbolFilterDropdown')));
      await tester.pumpAndSettle();
      await tester
          .ensureVisible(find.widgetWithText(MenuItemButton, 'NVDA').last);
      await tester.tap(find.widgetWithText(MenuItemButton, 'NVDA').last,
          warnIfMissed: false);
      await tester.pumpAndSettle();

      expect(repository.lastSymbol, 'NVDA');
    });
  });
}

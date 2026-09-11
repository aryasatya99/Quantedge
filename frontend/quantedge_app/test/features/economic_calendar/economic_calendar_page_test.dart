// Widget tests: EconomicCalendarPage
//
// Memverifikasi state machine (initial/loading/success/empty/error),
// rendering event, filter interaction, dan detail sheet -- menggunakan
// fake repository (tanpa jaringan sungguhan), mengikuti pola yang sama
// dengan test/features/auth/forgot_password_page_test.dart.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/economic_calendar/data/economic_calendar_repository.dart';
import 'package:quantedge_app/features/economic_calendar/domain/economic_event.dart';
import 'package:quantedge_app/features/economic_calendar/domain/event_impact.dart';
import 'package:quantedge_app/features/economic_calendar/presentation/pages/economic_calendar_page.dart';
import 'package:quantedge_app/features/economic_calendar/presentation/providers/economic_calendar_provider.dart';
import 'package:quantedge_app/features/economic_calendar/presentation/widgets/economic_event_detail_sheet.dart';

class _FakeEconomicCalendarRepository extends EconomicCalendarRepository {
  _FakeEconomicCalendarRepository({
    this.events = const [],
    this.shouldThrow = false,
    this.neverResolve = false,
  }) : super(Dio());

  final List<EconomicEvent> events;
  final bool shouldThrow;
  final bool neverResolve;

  String? lastCountry;
  String? lastCurrency;
  EventImpact? lastImpact;
  int callCount = 0;

  @override
  Future<List<EconomicEvent>> getEvents({
    required DateTime from,
    required DateTime to,
    String? country,
    String? currency,
    EventImpact? impact,
  }) async {
    callCount++;
    lastCountry = country;
    lastCurrency = currency;
    lastImpact = impact;

    if (neverResolve) {
      return Completer<List<EconomicEvent>>().future;
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return events;
  }
}

EconomicEvent _sampleEvent({
  String id = 'evt-1',
  String event = 'CPI y/y',
  String country = 'US',
  String currency = 'USD',
  EventImpact impact = EventImpact.high,
  double? forecast = 3.0,
  double? previous = 3.1,
  double? actual,
}) {
  return EconomicEvent(
    id: id,
    event: event,
    country: country,
    currency: currency,
    dateTime: DateTime.now(),
    impact: impact,
    previous: previous,
    forecast: forecast,
    actual: actual,
    unit: '%',
    source: 'Test Source',
  );
}

Future<void> _pumpPage(
    WidgetTester tester, EconomicCalendarRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        economicCalendarRepositoryProvider.overrideWithValue(repository)
      ],
      // EconomicCalendarPage no longer renders its own Scaffold/AppBar
      // (redesign -- AppShell's topbar already shows the page title,
      // same as Dashboard/Portfolio/Reports/News), so the test provides
      // one directly.
      child: const MaterialApp(home: Scaffold(body: EconomicCalendarPage())),
    ),
  );
}

void main() {
  group('EconomicCalendarPage', () {
    testWidgets('loading state shows a progress indicator', (tester) async {
      final repository = _FakeEconomicCalendarRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });

    testWidgets('successful state renders event cards', (tester) async {
      final repository =
          _FakeEconomicCalendarRepository(events: [_sampleEvent()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('CPI y/y'), findsOneWidget);
      expect(find.text('HIGH'), findsWidgets);
      expect(find.textContaining('Forecast'), findsOneWidget);
      expect(find.textContaining('Previous'), findsOneWidget);
    });

    testWidgets('empty state shows empty message, not an error',
        (tester) async {
      final repository = _FakeEconomicCalendarRepository(events: const []);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(
        find.text(
            'Tidak ada event ekonomi pada rentang & filter yang dipilih.'),
        findsOneWidget,
      );
      expect(find.text('Unable to load economic calendar.'), findsNothing);
    });

    testWidgets('error state shows retry button and retry re-fetches',
        (tester) async {
      final repository = _FakeEconomicCalendarRepository(shouldThrow: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Unable to load economic calendar.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.callCount;
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBeforeRetry + 1);
    });

    testWidgets('tapping an event opens the detail sheet with full fields',
        (tester) async {
      final repository = _FakeEconomicCalendarRepository(
        events: [_sampleEvent(actual: null, forecast: 3.0, previous: 3.1)],
      );

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.text('CPI y/y'));
      await tester.pumpAndSettle();

      final sheet = find.byType(EconomicEventDetailSheet);
      expect(sheet, findsOneWidget);
      expect(find.descendant(of: sheet, matching: find.text('Country')),
          findsOneWidget);
      expect(find.descendant(of: sheet, matching: find.text('Currency')),
          findsOneWidget);
      expect(find.descendant(of: sheet, matching: find.text('Date & Time')),
          findsOneWidget);
      expect(find.descendant(of: sheet, matching: find.text('Source')),
          findsOneWidget);
      // Actual belum tersedia (null) -- HARUS tampil "N/A", bukan angka palsu.
      expect(find.descendant(of: sheet, matching: find.text('N/A')),
          findsOneWidget);
    });

    testWidgets('quick range selector triggers a new fetch', (tester) async {
      final repository =
          _FakeEconomicCalendarRepository(events: [_sampleEvent()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      final callCountBefore = repository.callCount;
      await tester.tap(find.text('This Week'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBefore + 1);
    });

    testWidgets('impact filter selection is forwarded to the repository',
        (tester) async {
      final repository =
          _FakeEconomicCalendarRepository(events: [_sampleEvent()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('impactFilterDropdown')));
      await tester.pumpAndSettle();
      // Entry menu DropdownMenu di-render sebagai MenuItemButton -- pakai
      // finder bertipe spesifik ini (bukan find.text biasa) supaya tidak
      // salah kena ImpactBadge "HIGH" pada kartu event di baliknya.
      await tester
          .ensureVisible(find.widgetWithText(MenuItemButton, 'HIGH').last);
      await tester.tap(find.widgetWithText(MenuItemButton, 'HIGH').last,
          warnIfMissed: false);
      await tester.pumpAndSettle();

      expect(repository.lastImpact, EventImpact.high);
    });
  });
}

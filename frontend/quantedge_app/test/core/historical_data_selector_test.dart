// Widget tests: HistoricalDataSelector

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/core/widgets/historical_data_selector.dart';

void main() {
  group('HistoricalDataSelector', () {
    testWidgets('renders symbol field and date buttons with placeholder text',
        (tester) async {
      final controller = TextEditingController();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: HistoricalDataSelector(
              symbolController: controller,
              startDate: null,
              endDate: null,
              onStartDateChanged: (_) {},
              onEndDateChanged: (_) {},
            ),
          ),
        ),
      );

      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);
      expect(find.textContaining('Start: Select date'), findsOneWidget);
      expect(find.textContaining('End: Select date'), findsOneWidget);
    });

    testWidgets('picking start date invokes onStartDateChanged',
        (tester) async {
      final controller = TextEditingController();
      DateTime? pickedStart;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: HistoricalDataSelector(
              symbolController: controller,
              startDate: null,
              endDate: null,
              onStartDateChanged: (d) => pickedStart = d,
              onEndDateChanged: (_) {},
            ),
          ),
        ),
      );

      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      expect(pickedStart, isNotNull);
    });

    testWidgets('disabled selector does not respond to taps', (tester) async {
      final controller = TextEditingController();
      var callCount = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: HistoricalDataSelector(
              symbolController: controller,
              startDate: null,
              endDate: null,
              enabled: false,
              onStartDateChanged: (_) => callCount++,
              onEndDateChanged: (_) => callCount++,
            ),
          ),
        ),
      );

      final field = tester.widget<TextField>(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
      );
      expect(field.enabled, isFalse);

      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      expect(callCount, 0);
    });
  });
}

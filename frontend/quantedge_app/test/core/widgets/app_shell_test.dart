// Widget tests: AppShell (redesign -- dark fintech sidebar + topbar)
//
// Memverifikasi: (1) SEMUA 15 route existing tetap bisa dipilih lewat
// sidebar baru (kontrak selectedIndex/onDestinationSelected TIDAK
// berubah, jadi go_router TIDAK perlu disentuh), (2) grouping section
// sidebar tampil, (3) toggle Demo/Live topbar MURNI visual/lokal
// (tidak butuh provider tambahan untuk berfungsi).

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/core/widgets/app_shell.dart';

Future<void> _pumpShell(WidgetTester tester,
    {int selectedIndex = 0, ValueChanged<int>? onSelect}) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      child: MaterialApp(
        home: AppShell(
          selectedIndex: selectedIndex,
          onDestinationSelected: onSelect ?? (_) {},
          child: const Center(child: Text('PAGE CONTENT')),
        ),
      ),
    ),
  );
}

void main() {
  testWidgets('renders all 16 existing nav destinations grouped by section',
      (tester) async {
    await _pumpShell(tester);
    await tester.pump();

    for (var i = 0; i < 16; i++) {
      expect(find.byKey(ValueKey('sidebarNavItem_$i')), findsOneWidget);
    }
    expect(find.text('OVERVIEW'), findsOneWidget);
    expect(find.text('MARKETS'), findsOneWidget);
    expect(find.text('ANALYSIS'), findsOneWidget);
    expect(find.text('INTELLIGENCE'), findsOneWidget);
    expect(find.text('SYSTEM'), findsOneWidget);
  });

  testWidgets(
      'tapping a nav item calls onDestinationSelected with the correct index',
      (tester) async {
    int? selected;
    await _pumpShell(tester, onSelect: (i) => selected = i);
    await tester.pump();

    await tester.tap(find.byKey(const Key('sidebarNavItem_5')));
    await tester.pump();

    expect(selected, 5);
  });

  testWidgets('topbar shows the page title matching selectedIndex',
      (tester) async {
    await _pumpShell(tester, selectedIndex: 5);
    await tester.pump();

    expect(find.text('Backtesting'),
        findsNWidgets(2)); // sidebar nav label + topbar title
    expect(find.text('PAGE CONTENT'), findsOneWidget);
  });

  testWidgets(
      'topbar shows Markets title for the appended 16th destination (index 15)',
      (tester) async {
    await _pumpShell(tester, selectedIndex: 15);
    await tester.pump();

    expect(find.text('Markets'),
        findsNWidgets(2)); // sidebar nav label + topbar title
    expect(find.text('PAGE CONTENT'), findsOneWidget);
  });

  testWidgets(
      'Demo/Live toggle is visual-only: switching hides the SIMULATED DATA badge',
      (tester) async {
    await _pumpShell(tester);
    await tester.pump();

    expect(find.text('SIMULATED DATA'), findsOneWidget);

    await tester.tap(find.text('Live'));
    await tester.pump();

    expect(find.text('SIMULATED DATA'), findsNothing);
  });
}

import 'package:flutter/material.dart';

import 'app_sidebar.dart';
import 'app_topbar.dart';

/// App shell dark fintech (sidebar bergrup + topbar) -- pengganti
/// `NavigationRail` flat sebelumnya, referensi visual di
/// design-reference/. Kontrak publik (`selectedIndex`,
/// `onDestinationSelected`) DIPERTAHANKAN PERSIS SAMA supaya
/// `app_router.dart` (StatefulShellRoute, 15 branch) TIDAK PERLU
/// diubah sama sekali.
///
/// Index 0-14 di bawah HARUS tetap SAMA URUTAN dengan branches di
/// app_router.dart -- lihat AppSidebar untuk pemetaan index ke
/// label/section. Index 15 (Markets) ditambahkan sebagai branch ke-16
/// yang di-append di akhir app_router.dart -- index 0-14 TIDAK
/// berubah urutan.
class AppShell extends StatelessWidget {
  final Widget child;
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  const AppShell({
    super.key,
    required this.child,
    required this.selectedIndex,
    required this.onDestinationSelected,
  });

  static const List<String> _pageTitles = [
    'Dashboard',
    'Watchlist',
    'Portfolio',
    'Option Pricer',
    'Risk Analytics',
    'Backtesting',
    'Portfolio Theory',
    'Machine Learning',
    'Economic Calendar',
    'News',
    'Reports',
    'Strategy Builder',
    'Factor Model',
    'Research',
    'Settings',
    'Markets',
    'Event-Driven Backtest',
  ];

  @override
  Widget build(BuildContext context) {
    final isWideScreen = MediaQuery.of(context).size.width >= 900;
    final title = selectedIndex >= 0 && selectedIndex < _pageTitles.length
        ? _pageTitles[selectedIndex]
        : '';

    if (isWideScreen) {
      return Scaffold(
        body: Row(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            AppSidebar(
              selectedIndex: selectedIndex,
              onDestinationSelected: onDestinationSelected,
            ),
            Expanded(
              child: Column(
                children: [
                  AppTopBar(title: title),
                  Expanded(child: child),
                ],
              ),
            ),
          ],
        ),
      );
    }

    // Viewport sempit (mis. mobile) -- sidebar/topbar desktop tidak
    // muat, fallback ke NavigationBar bawah SAMA seperti sebelumnya
    // (redesign ini fokus desktop, lihat brief) supaya app tetap
    // bisa dipakai di layar kecil tanpa layout rusak.
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: selectedIndex,
        onDestinationSelected: onDestinationSelected,
        destinations: const [
          NavigationDestination(
              icon: Icon(Icons.dashboard_outlined), label: 'Dashboard'),
          NavigationDestination(
              icon: Icon(Icons.visibility_outlined), label: 'Watchlist'),
          NavigationDestination(
              icon: Icon(Icons.pie_chart_outline), label: 'Portfolio'),
          NavigationDestination(
              icon: Icon(Icons.calculate_outlined), label: 'Quant'),
          NavigationDestination(
              icon: Icon(Icons.warning_amber_outlined), label: 'Risk'),
          NavigationDestination(
              icon: Icon(Icons.show_chart_outlined), label: 'Backtest'),
          NavigationDestination(
              icon: Icon(Icons.insights_outlined), label: 'Theory'),
          NavigationDestination(
              icon: Icon(Icons.psychology_outlined), label: 'ML'),
          NavigationDestination(
              icon: Icon(Icons.calendar_month_outlined), label: 'Calendar'),
          NavigationDestination(
              icon: Icon(Icons.article_outlined), label: 'News'),
          NavigationDestination(
              icon: Icon(Icons.summarize_outlined), label: 'Reports'),
          NavigationDestination(
              icon: Icon(Icons.rule_outlined), label: 'Strategy'),
          NavigationDestination(
              icon: Icon(Icons.scatter_plot_outlined), label: 'Factors'),
          NavigationDestination(
              icon: Icon(Icons.auto_graph_outlined), label: 'Research'),
          NavigationDestination(
              icon: Icon(Icons.settings_outlined), label: 'Settings'),
          NavigationDestination(
              icon: Icon(Icons.storefront_outlined), label: 'Markets'),
          NavigationDestination(
              icon: Icon(Icons.bolt_outlined), label: 'Event Backtest'),
        ],
      ),
    );
  }
}

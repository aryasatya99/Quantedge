import 'package:flutter/material.dart';

import '../constants/app_constants.dart';
import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';
import '../theme/app_typography.dart';

class _NavItem {
  final int index;
  final IconData icon;
  final IconData selectedIcon;
  final String label;

  const _NavItem({
    required this.index,
    required this.icon,
    required this.selectedIcon,
    required this.label,
  });
}

class _NavSection {
  final String title;
  final List<_NavItem> items;

  const _NavSection({required this.title, required this.items});
}

/// Sidebar dark bergrup (OVERVIEW/MARKETS/ANALYSIS/INTELLIGENCE/SYSTEM),
/// menggantikan `NavigationRail` flat sebelumnya -- lihat AppShell.
///
/// PENTING: 16 destination di bawah adalah PERSIS 16 route existing
/// dari `app_router.dart` (index harus SAMA URUTAN dengan
/// StatefulShellRoute branches -- lihat AppShell). Index 0-14 TIDAK
/// diubah urutannya; Markets (index 15) ditambahkan sebagai branch
/// ke-16 yang di-append di akhir (lihat app_router.dart). Pengelompokan
/// section adalah
/// keputusan visual (referensi Figma tidak punya route "Quant"/
/// "Strategy Builder"/dst secara eksplisit, jadi dipetakan ke section
/// yang paling masuk akal secara semantik):
/// - OVERVIEW: Dashboard.
/// - MARKETS: fitur terkait data pasar/berita (Watchlist, News,
///   Economic Calendar).
/// - ANALYSIS: fitur analisis portfolio/strategi (Portfolio,
///   Backtesting, Risk, Portfolio Theory, Factor Model, Strategy
///   Builder, Quant/Option Pricer).
/// - INTELLIGENCE: fitur berbasis ML/AI (ML Prediction, Research).
/// - SYSTEM: Reports, Settings.
class AppSidebar extends StatelessWidget {
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  const AppSidebar({
    super.key,
    required this.selectedIndex,
    required this.onDestinationSelected,
  });

  static const List<_NavSection> _sections = [
    _NavSection(
      title: 'OVERVIEW',
      items: [
        _NavItem(
            index: 0,
            icon: Icons.dashboard_outlined,
            selectedIcon: Icons.dashboard,
            label: 'Dashboard'),
      ],
    ),
    _NavSection(
      title: 'MARKETS',
      items: [
        _NavItem(
            index: 1,
            icon: Icons.visibility_outlined,
            selectedIcon: Icons.visibility,
            label: 'Watchlist'),
        _NavItem(
            index: 15,
            icon: Icons.storefront_outlined,
            selectedIcon: Icons.storefront,
            label: 'Markets'),
        _NavItem(
            index: 9,
            icon: Icons.article_outlined,
            selectedIcon: Icons.article,
            label: 'News'),
        _NavItem(
          index: 8,
          icon: Icons.calendar_month_outlined,
          selectedIcon: Icons.calendar_month,
          label: 'Economic Calendar',
        ),
      ],
    ),
    _NavSection(
      title: 'ANALYSIS',
      items: [
        _NavItem(
            index: 2,
            icon: Icons.pie_chart_outline,
            selectedIcon: Icons.pie_chart,
            label: 'Portfolio'),
        _NavItem(
            index: 5,
            icon: Icons.show_chart_outlined,
            selectedIcon: Icons.show_chart,
            label: 'Backtesting'),
        _NavItem(
            index: 4,
            icon: Icons.warning_amber_outlined,
            selectedIcon: Icons.warning_amber,
            label: 'Risk Analytics'),
        _NavItem(
            index: 6,
            icon: Icons.insights_outlined,
            selectedIcon: Icons.insights,
            label: 'Portfolio Theory'),
        _NavItem(
            index: 12,
            icon: Icons.scatter_plot_outlined,
            selectedIcon: Icons.scatter_plot,
            label: 'Factor Model'),
        _NavItem(
            index: 11,
            icon: Icons.rule_outlined,
            selectedIcon: Icons.rule,
            label: 'Strategy Builder'),
        _NavItem(
            index: 3,
            icon: Icons.calculate_outlined,
            selectedIcon: Icons.calculate,
            label: 'Option Pricer'),
        _NavItem(
            index: 16,
            icon: Icons.bolt_outlined,
            selectedIcon: Icons.bolt,
            label: 'Event-Driven Backtest'),
      ],
    ),
    _NavSection(
      title: 'INTELLIGENCE',
      items: [
        _NavItem(
            index: 7,
            icon: Icons.psychology_outlined,
            selectedIcon: Icons.psychology,
            label: 'Machine Learning'),
        _NavItem(
            index: 13,
            icon: Icons.auto_graph_outlined,
            selectedIcon: Icons.auto_graph,
            label: 'Research'),
      ],
    ),
    _NavSection(
      title: 'SYSTEM',
      items: [
        _NavItem(
            index: 10,
            icon: Icons.summarize_outlined,
            selectedIcon: Icons.summarize,
            label: 'Reports'),
        _NavItem(
            index: 14,
            icon: Icons.settings_outlined,
            selectedIcon: Icons.settings,
            label: 'Settings'),
      ],
    ),
  ];

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 248,
      decoration: const BoxDecoration(
        color: AppColors.background,
        border: Border(right: BorderSide(color: AppColors.border)),
      ),
      child: Column(
        children: [
          const _SidebarHeader(),
          const Divider(height: 1, color: AppColors.border),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
              children: _sections
                  .map((section) => _SidebarSection(
                        section: section,
                        selectedIndex: selectedIndex,
                        onDestinationSelected: onDestinationSelected,
                      ))
                  .toList(),
            ),
          ),
          const Divider(height: 1, color: AppColors.border),
          Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Text(
              'v${AppConstants.appVersion} — ${AppConstants.appName}',
              style: AppTypography.metricSubLabel,
            ),
          ),
        ],
      ),
    );
  }
}

class _SidebarHeader extends StatelessWidget {
  const _SidebarHeader();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Row(
        children: [
          Container(
            width: 28,
            height: 28,
            decoration: BoxDecoration(
              color: AppColors.accentBlue,
              borderRadius: BorderRadius.circular(6),
            ),
            child: const Icon(Icons.bolt, color: Colors.white, size: 18),
          ),
          const SizedBox(width: AppSpacing.sm),
          Text(
            AppConstants.appName,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }
}

class _SidebarSection extends StatelessWidget {
  final _NavSection section;
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  const _SidebarSection({
    required this.section,
    required this.selectedIndex,
    required this.onDestinationSelected,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg, AppSpacing.md, AppSpacing.lg, AppSpacing.xs),
          child: Text(section.title, style: AppTypography.navSectionLabel),
        ),
        ...section.items.map((item) => _SidebarTile(
              item: item,
              isSelected: item.index == selectedIndex,
              onTap: () => onDestinationSelected(item.index),
            )),
      ],
    );
  }
}

class _SidebarTile extends StatelessWidget {
  final _NavItem item;
  final bool isSelected;
  final VoidCallback onTap;

  const _SidebarTile(
      {required this.item, required this.isSelected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      key: ValueKey('sidebarNavItem_${item.index}'),
      onTap: onTap,
      child: Container(
        margin:
            const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 1),
        padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.sm, vertical: AppSpacing.sm),
        decoration: BoxDecoration(
          color: isSelected ? AppColors.surfaceElevated : Colors.transparent,
          borderRadius: BorderRadius.circular(6),
          border: Border(
            left: BorderSide(
              color: isSelected ? AppColors.accentBlue : Colors.transparent,
              width: 2,
            ),
          ),
        ),
        child: Row(
          children: [
            const SizedBox(width: AppSpacing.sm),
            Icon(
              isSelected ? item.selectedIcon : item.icon,
              size: 18,
              color:
                  isSelected ? AppColors.accentBlue : AppColors.textSecondary,
            ),
            const SizedBox(width: AppSpacing.sm),
            Expanded(
              child: Text(
                item.label,
                style: AppTypography.navLabel.copyWith(
                  color: isSelected
                      ? AppColors.textPrimary
                      : AppColors.textSecondary,
                  fontWeight: isSelected ? FontWeight.w600 : FontWeight.w500,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

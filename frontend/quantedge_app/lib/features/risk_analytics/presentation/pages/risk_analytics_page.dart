import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../widgets/monte_carlo_tab.dart';
import '../widgets/stress_test_tab.dart';
import '../widgets/var_tab.dart';

/// Risk Analytics -- restyled to match the Dashboard/Portfolio/Watchlist
/// redesign's dark "fintech" design system (SWFTLT visual reference),
/// while the underlying data flow is UNCHANGED: each tab still calls
/// `riskAnalyticsRepositoryProvider` (POST /risk/var[/historical],
/// /risk/monte-carlo[/historical], GET|POST /risk/stress-test[/historical])
/// directly -- no new endpoints, no new state management. The Material
/// `DefaultTabController`/`TabBar`/`TabBarView` mechanism is kept
/// (local UI state, same as SWFTLT's own local tab state) -- only its
/// visual styling changes.
class RiskAnalyticsPage extends StatelessWidget {
  const RiskAnalyticsPage({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      child: ColoredBox(
        color: AppColors.background,
        child: Column(
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
              decoration: const BoxDecoration(
                border: Border(bottom: BorderSide(color: AppColors.border)),
              ),
              child: const TabBar(
                isScrollable: true,
                tabAlignment: TabAlignment.start,
                indicatorColor: AppColors.accentBlue,
                indicatorWeight: 2,
                labelColor: AppColors.textPrimary,
                unselectedLabelColor: AppColors.textSecondary,
                labelStyle:
                    TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                unselectedLabelStyle:
                    TextStyle(fontSize: 12, fontWeight: FontWeight.w400),
                dividerColor: Colors.transparent,
                tabs: [
                  Tab(text: 'Value at Risk'),
                  Tab(text: 'Monte Carlo'),
                  Tab(text: 'Stress Testing'),
                ],
              ),
            ),
            const Expanded(
              child: TabBarView(
                children: [
                  VarTab(),
                  MonteCarloTab(),
                  StressTestTab(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

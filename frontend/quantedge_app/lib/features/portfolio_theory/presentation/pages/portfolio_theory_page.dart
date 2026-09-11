import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../widgets/capm_tab.dart';
import '../widgets/efficient_frontier_tab.dart';
import '../widgets/factor_regression_tab.dart';
import '../widgets/fama_french_five_tab.dart';
import '../widgets/fama_french_tab.dart';
import '../widgets/optimizer_tab.dart';
import '../widgets/portfolio_metrics_tab.dart';
import '../widgets/rebalancing_tab.dart';

/// Portfolio Theory -- restyled to match the Dashboard/Portfolio/
/// Watchlist/Risk Analytics/Backtesting redesign's dark "fintech"
/// design system (SWFTLT visual reference), using the SAME
/// `DefaultTabController`/`TabBar`/`TabBarView` styling pattern
/// established in those pages. Data flow, providers, and repository
/// calls in each tab are UNCHANGED.
class PortfolioTheoryPage extends StatelessWidget {
  const PortfolioTheoryPage({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 8,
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
                  Tab(text: 'CAPM'),
                  Tab(text: 'Portfolio Metrics'),
                  Tab(text: 'Optimizer'),
                  Tab(text: 'Efficient Frontier'),
                  Tab(text: 'Factor Regression'),
                  Tab(text: 'Fama-French 3'),
                  Tab(text: 'Fama-French 5'),
                  Tab(text: 'Rebalancing'),
                ],
              ),
            ),
            const Expanded(
              child: TabBarView(
                children: [
                  CapmTab(),
                  PortfolioMetricsTab(),
                  OptimizerTab(),
                  EfficientFrontierTab(),
                  FactorRegressionTab(),
                  FamaFrenchTab(),
                  FamaFrenchFiveTab(),
                  RebalancingTab(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

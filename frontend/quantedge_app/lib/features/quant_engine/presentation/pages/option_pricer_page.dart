import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../kelly_criterion/presentation/pages/kelly_calculator_page.dart';
import 'option_pricer_tab.dart';

/// Quant -- restyled to match the Dashboard/Portfolio/Watchlist/Risk
/// Analytics/Backtesting/Portfolio Theory/Factor Model redesign's dark
/// "fintech" design system (SWFTLT visual reference), using the SAME
/// `DefaultTabController`/`TabBar`/`TabBarView` styling pattern
/// established in those pages. Existing tab structure (Option Pricer +
/// Kelly Criterion) preserved as-is -- SWFTLT's own "Quant" page has no
/// Kelly Criterion tab, but that's an additional QuantEdge capability
/// beyond SWFTLT's scope, not something to remove.
class OptionPricerPage extends StatelessWidget {
  const OptionPricerPage({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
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
                  Tab(text: 'Option Pricer'),
                  Tab(text: 'Kelly Criterion'),
                ],
              ),
            ),
            const Expanded(
              child: TabBarView(
                children: [
                  OptionPricerTab(),
                  KellyCalculatorPage(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

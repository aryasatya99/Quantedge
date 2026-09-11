import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../widgets/classification_tab.dart';
import '../widgets/ml_comparison_tab.dart';
import '../widgets/return_prediction_tab.dart';
import '../widgets/walk_forward_tab.dart';

/// Machine Learning -- restyled to match the established dark
/// "fintech" design system (SWFTLT visual reference), using the SAME
/// `DefaultTabController`/`TabBar`/`TabBarView` styling pattern used
/// throughout the redesign. Existing tab structure preserved exactly
/// (Classification, Return Prediction, Walk-Forward, Comparison) --
/// data flow in each tab is UNCHANGED.
class MlPredictionPage extends StatelessWidget {
  const MlPredictionPage({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 4,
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
                  Tab(text: 'Classification'),
                  Tab(text: 'Return Prediction'),
                  Tab(text: 'Walk-Forward'),
                  Tab(text: 'Comparison'),
                ],
              ),
            ),
            const Expanded(
              child: TabBarView(
                children: [
                  ClassificationTab(),
                  ReturnPredictionTab(),
                  WalkForwardTab(),
                  MlComparisonTab(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

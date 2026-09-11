import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';

/// Drawdown-over-time line chart -- the existing return-based
/// BacktestingService only ever exposed scalar max-drawdown, never a
/// full drawdown curve, so there was no reusable chart for this. Same
/// fl_chart LineChart pattern as `EquityCurveChart` (backtesting
/// feature) for visual consistency, values are always <= 0.
class DrawdownCurveChart extends StatelessWidget {
  final List<double> drawdownCurve;

  const DrawdownCurveChart({super.key, required this.drawdownCurve});

  @override
  Widget build(BuildContext context) {
    if (drawdownCurve.isEmpty) {
      return const SizedBox.shrink();
    }
    final spots = drawdownCurve
        .asMap()
        .entries
        .map((entry) => FlSpot(entry.key.toDouble(), entry.value))
        .toList();
    final minY = drawdownCurve.reduce((a, b) => a < b ? a : b);

    return LineChart(
      LineChartData(
        minY: minY == 0 ? -0.01 : minY * 1.1,
        maxY: 0.01,
        gridData: const FlGridData(show: true),
        titlesData: const FlTitlesData(
          topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
          rightTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
        ),
        borderData: FlBorderData(show: true),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: false,
            color: AppColors.negative,
            barWidth: 2,
            dotData: const FlDotData(show: false),
            belowBarData: BarAreaData(
              show: true,
              color: AppColors.negative.withValues(alpha: 0.15),
            ),
          ),
        ],
      ),
    );
  }
}

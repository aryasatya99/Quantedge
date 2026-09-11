import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';

import '../../../../core/theme/app_colors.dart';

/// Chart equity curve -- diekstrak dari BacktestingPage supaya bisa
/// dipakai ulang oleh Strategy Builder (hasil backtest strategy custom
/// memakai BacktestResult yang SAMA, jadi chart-nya pun sama).
class EquityCurveChart extends StatelessWidget {
  final List<double> equityCurve;

  const EquityCurveChart({super.key, required this.equityCurve});

  @override
  Widget build(BuildContext context) {
    final spots = equityCurve
        .asMap()
        .entries
        .map((entry) => FlSpot(entry.key.toDouble(), entry.value))
        .toList();

    final minY = equityCurve.reduce((a, b) => a < b ? a : b);
    final maxY = equityCurve.reduce((a, b) => a > b ? a : b);
    final padding = (maxY - minY) * 0.1;

    return LineChart(
      LineChartData(
        minY: minY - padding,
        maxY: maxY + padding,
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
            color: AppColors.accentBlue,
            barWidth: 2,
            dotData: const FlDotData(show: false),
            belowBarData: BarAreaData(
              show: true,
              color: AppColors.accentBlue.withValues(alpha: 0.1),
            ),
          ),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';

import '../../../../core/models/trade.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';

/// Trade log table for a completed backtest -- ONLY rendered when the
/// backend actually returned trades (`include_trades: true` on
/// POST /backtest/run/historical). Demo (synthetic) mode never
/// populates this, since `runBacktest()` has no `include_trades`
/// parameter -- the caller must show an explicit "unavailable" state
/// instead, never fabricate rows.
class BacktestTradeLogTable extends StatelessWidget {
  final List<Trade> trades;

  const BacktestTradeLogTable({super.key, required this.trades});

  @override
  Widget build(BuildContext context) {
    const mono = TextStyle(
        fontFamily: 'monospace', fontSize: 12, color: AppColors.textSecondary);

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        headingRowHeight: 36,
        dataRowMinHeight: 40,
        dataRowMaxHeight: 44,
        columnSpacing: AppSpacing.xl,
        headingTextStyle: AppTypography.cardLabel,
        columns: const [
          DataColumn(label: Text('#'), numeric: true),
          DataColumn(label: Text('Entry')),
          DataColumn(label: Text('Exit')),
          DataColumn(label: Text('Direction')),
          DataColumn(label: Text('Return'), numeric: true),
          DataColumn(label: Text('Holding Periods'), numeric: true),
          DataColumn(label: Text('')),
        ],
        rows: trades.asMap().entries.map((entry) {
          final index = entry.key;
          final trade = entry.value;
          final isLong = trade.direction.toLowerCase() == 'long';

          return DataRow(
            cells: [
              DataCell(Text('${index + 1}', style: mono)),
              DataCell(
                  Text(trade.entryDate ?? '#${trade.entryIndex}', style: mono)),
              DataCell(
                  Text(trade.exitDate ?? '#${trade.exitIndex}', style: mono)),
              DataCell(Text(
                trade.direction,
                style: TextStyle(
                  fontFamily: 'monospace',
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: isLong ? AppColors.positive : AppColors.negative,
                ),
              )),
              DataCell(Text(
                '${trade.returnPct >= 0 ? '+' : ''}${(trade.returnPct * 100).toStringAsFixed(2)}%',
                style: TextStyle(
                  fontFamily: 'monospace',
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: AppColors.deltaColor(trade.returnPct),
                ),
              )),
              DataCell(Text('${trade.holdingPeriods}', style: mono)),
              DataCell(
                trade.isOpenAtEnd
                    ? const Text(
                        'OPEN',
                        style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            color: AppColors.warning),
                      )
                    : const SizedBox.shrink(),
              ),
            ],
          );
        }).toList(),
      ),
    );
  }
}

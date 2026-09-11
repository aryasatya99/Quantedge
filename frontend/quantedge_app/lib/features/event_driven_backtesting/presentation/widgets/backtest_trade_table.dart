import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/event_driven_backtest_result.dart';

/// Completed-trade log table for the event-driven engine's
/// `CompletedTrade` shape (entry/exit timestamp+price, net PnL,
/// return %, holding period in bars) -- a different shape from the
/// existing return-based engine's `Trade` (entry/exit index only), so
/// not a fit for the existing `backtest_trade_log_table.dart`.
class BacktestTradeTable extends StatelessWidget {
  final List<BacktestTrade> trades;

  const BacktestTradeTable({super.key, required this.trades});

  @override
  Widget build(BuildContext context) {
    if (trades.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: AppSpacing.md),
        child: Text('No trades executed', style: AppTypography.metricSubLabel),
      );
    }

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        columns: const [
          DataColumn(label: Text('Entry')),
          DataColumn(label: Text('Exit')),
          DataColumn(label: Text('Entry Price'), numeric: true),
          DataColumn(label: Text('Exit Price'), numeric: true),
          DataColumn(label: Text('Qty'), numeric: true),
          DataColumn(label: Text('Net PnL'), numeric: true),
          DataColumn(label: Text('Return %'), numeric: true),
          DataColumn(label: Text('Bars Held'), numeric: true),
        ],
        rows: trades
            .map((trade) => DataRow(cells: [
                  DataCell(Text(_formatDate(trade.entryTimestamp))),
                  DataCell(Text(_formatDate(trade.exitTimestamp))),
                  DataCell(Text(trade.entryPrice.toStringAsFixed(2))),
                  DataCell(Text(trade.exitPrice.toStringAsFixed(2))),
                  DataCell(Text(trade.quantity.toStringAsFixed(6))),
                  DataCell(Text(
                    trade.netPnl.toStringAsFixed(2),
                    style: TextStyle(color: AppColors.deltaColor(trade.netPnl)),
                  )),
                  DataCell(Text(
                    '${(trade.returnPct * 100).toStringAsFixed(2)}%',
                    style: TextStyle(color: AppColors.deltaColor(trade.returnPct)),
                  )),
                  DataCell(Text('${trade.holdingPeriodBars}')),
                ]))
            .toList(),
      ),
    );
  }

  String _formatDate(DateTime date) =>
      '${date.year}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';
}

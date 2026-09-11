import 'package:flutter/material.dart';

import '../models/trade.dart';

/// Tabel trade -- dipakai BERSAMA oleh Research, ML Walk-Forward, dan
/// ML Comparison (SEMUA endpoint yang mendukung `include_trades`),
/// TIDAK diduplikasi per-fitur. Hanya menampilkan field yang BENAR-BENAR
/// ada di response backend (lihat Trade.fromJson) -- TIDAK ADA kolom
/// yang dikarang.
class TradeTable extends StatelessWidget {
  final List<Trade> trades;
  final TradeStats? stats;

  const TradeTable({super.key, required this.trades, this.stats});

  @override
  Widget build(BuildContext context) {
    if (trades.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 16),
        child: Text('No trades were generated for this run.'),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (stats != null) _buildStatsSummary(context, stats!),
        const SizedBox(height: 12),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: DataTable(
            key: const Key('tradeDataTable'),
            columns: const [
              DataColumn(label: Text('Entry')),
              DataColumn(label: Text('Exit')),
              DataColumn(label: Text('Direction')),
              DataColumn(label: Text('Return')),
              DataColumn(label: Text('Holding')),
              DataColumn(label: Text('Status')),
            ],
            rows: trades
                .map(
                  (trade) => DataRow(
                    cells: [
                      DataCell(Text(trade.entryDate ?? '#${trade.entryIndex}')),
                      DataCell(Text(trade.exitDate ?? '#${trade.exitIndex}')),
                      DataCell(Text(trade.direction)),
                      DataCell(
                        Text(
                          '${(trade.returnPct * 100).toStringAsFixed(2)}%',
                          style: TextStyle(
                            color: trade.returnPct >= 0
                                ? Colors.green.shade700
                                : Colors.red.shade700,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                      DataCell(Text('${trade.holdingPeriods}')),
                      DataCell(
                        Text(trade.isOpenAtEnd ? 'Open' : 'Closed'),
                      ),
                    ],
                  ),
                )
                .toList(),
          ),
        ),
      ],
    );
  }

  Widget _buildStatsSummary(BuildContext context, TradeStats stats) {
    return Wrap(
      spacing: 20,
      runSpacing: 8,
      children: [
        _stat(context, 'Total Trades', '${stats.totalTrades}'),
        _stat(context, 'Win Rate',
            '${(stats.tradeWinRate * 100).toStringAsFixed(1)}%'),
        _stat(
          context,
          'Profit Factor',
          stats.profitFactor != null
              ? stats.profitFactor!.toStringAsFixed(2)
              : 'N/A',
        ),
        _stat(context, 'Expectancy',
            '${(stats.expectancy * 100).toStringAsFixed(2)}%'),
        _stat(
          context,
          'Average Win',
          stats.averageWin != null
              ? '${(stats.averageWin! * 100).toStringAsFixed(2)}%'
              : 'N/A',
        ),
        _stat(
          context,
          'Average Loss',
          stats.averageLoss != null
              ? '${(stats.averageLoss! * 100).toStringAsFixed(2)}%'
              : 'N/A',
        ),
        _stat(
          context,
          'Largest Win',
          stats.largestWin != null
              ? '${(stats.largestWin! * 100).toStringAsFixed(2)}%'
              : 'N/A',
        ),
        _stat(
          context,
          'Largest Loss',
          stats.largestLoss != null
              ? '${(stats.largestLoss! * 100).toStringAsFixed(2)}%'
              : 'N/A',
        ),
        _stat(context, 'Winning Streak', '${stats.winningStreak}'),
        _stat(context, 'Losing Streak', '${stats.losingStreak}'),
      ],
    );
  }

  Widget _stat(BuildContext context, String label, String value) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: Theme.of(context).textTheme.bodySmall),
        Text(value,
            style: Theme.of(context)
                .textTheme
                .titleSmall
                ?.copyWith(fontWeight: FontWeight.bold)),
      ],
    );
  }
}

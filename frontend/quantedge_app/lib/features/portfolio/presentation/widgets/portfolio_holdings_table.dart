import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../reports/domain/portfolio_report.dart';
import '../../domain/holding.dart';

/// Holdings/positions table for Portfolio -- the source of truth for
/// rows and the delete action is `Holding` (portfolioProvider, the
/// real CRUD list), matched by symbol against `ReportHoldingItem`
/// (reportsNotifierProvider -- same provider Dashboard/Reports already
/// use, NOT a new endpoint) purely to enrich the row with current
/// price/market value/P&L/weight. When enrichment is unavailable
/// (report still loading, failed, or the symbol has no live price),
/// those columns show "N/A" explicitly -- never fabricated.
class PortfolioHoldingsTable extends StatelessWidget {
  final List<Holding> holdings;
  final List<ReportHoldingItem>? enrichment;
  final void Function(Holding holding) onDelete;

  const PortfolioHoldingsTable({
    super.key,
    required this.holdings,
    required this.enrichment,
    required this.onDelete,
  });

  ReportHoldingItem? _matchFor(Holding holding) {
    final items = enrichment;
    if (items == null) return null;
    for (final item in items) {
      if (item.symbol == holding.symbol) return item;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    const monoSecondary = TextStyle(
        fontFamily: 'monospace', color: AppColors.textSecondary, fontSize: 13);
    const monoPrimary = TextStyle(
        fontFamily: 'monospace', color: AppColors.textPrimary, fontSize: 13);

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        headingRowHeight: 36,
        dataRowMinHeight: 44,
        dataRowMaxHeight: 52,
        columnSpacing: AppSpacing.xl,
        headingTextStyle: AppTypography.cardLabel,
        columns: const [
          DataColumn(label: Text('Symbol')),
          DataColumn(label: Text('Quantity'), numeric: true),
          DataColumn(label: Text('Avg Cost'), numeric: true),
          DataColumn(label: Text('Price'), numeric: true),
          DataColumn(label: Text('Market Value'), numeric: true),
          DataColumn(label: Text('P&L'), numeric: true),
          DataColumn(label: Text('Weight'), numeric: true),
          DataColumn(label: Text('')),
        ],
        rows: holdings.map((holding) {
          final match = _matchFor(holding);
          final priceAvailable = match?.priceAvailable ?? false;
          final pnl = priceAvailable ? match!.unrealizedPnl : null;

          return DataRow(
            key: ValueKey('portfolioHoldingRow_${holding.id}'),
            cells: [
              DataCell(Text(
                holding.symbol,
                style: AppTypography.metricValue.copyWith(fontSize: 13),
              )),
              DataCell(Text(holding.quantity.toStringAsFixed(4),
                  style: monoSecondary)),
              DataCell(Text('\$${holding.averageBuyPrice.toStringAsFixed(2)}',
                  style: monoSecondary)),
              DataCell(Text(
                priceAvailable
                    ? '\$${match!.currentPrice!.toStringAsFixed(2)}'
                    : 'N/A',
                style: priceAvailable
                    ? monoPrimary
                    : monoSecondary.copyWith(color: AppColors.textMuted),
              )),
              DataCell(Text(
                priceAvailable
                    ? '\$${match!.marketValue!.toStringAsFixed(2)}'
                    : 'N/A',
                style: priceAvailable
                    ? monoPrimary
                    : monoSecondary.copyWith(color: AppColors.textMuted),
              )),
              DataCell(Text(
                pnl != null
                    ? '${pnl >= 0 ? '+' : ''}\$${pnl.toStringAsFixed(2)}'
                    : 'N/A',
                style: TextStyle(
                  fontFamily: 'monospace',
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: pnl != null
                      ? AppColors.deltaColor(pnl)
                      : AppColors.textMuted,
                ),
              )),
              DataCell(Text(
                priceAvailable
                    ? '${match!.weightPercent!.toStringAsFixed(1)}%'
                    : 'N/A',
                style: priceAvailable
                    ? monoSecondary
                    : monoSecondary.copyWith(color: AppColors.textMuted),
              )),
              DataCell(IconButton(
                key: ValueKey('deleteHolding_${holding.id}'),
                icon: const Icon(Icons.delete_outline,
                    size: 18, color: AppColors.textMuted),
                tooltip: 'Delete holding',
                onPressed: () => onDelete(holding),
              )),
            ],
          );
        }).toList(),
      ),
    );
  }
}

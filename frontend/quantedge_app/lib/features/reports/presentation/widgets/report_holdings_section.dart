import 'package:flutter/material.dart';

import '../../domain/portfolio_report.dart';

class ReportHoldingsSection extends StatelessWidget {
  final List<ReportHoldingItem> holdings;

  const ReportHoldingsSection({super.key, required this.holdings});

  @override
  Widget build(BuildContext context) {
    if (holdings.isEmpty) {
      return const Text('No holdings in this portfolio.');
    }

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        columns: const [
          DataColumn(label: Text('Symbol')),
          DataColumn(label: Text('Quantity')),
          DataColumn(label: Text('Avg Cost')),
          DataColumn(label: Text('Price')),
          DataColumn(label: Text('Market Value')),
          DataColumn(label: Text('P&L')),
          DataColumn(label: Text('Weight')),
        ],
        rows: holdings.map((h) {
          final pnlColor =
              (h.unrealizedPnl ?? 0) >= 0 ? Colors.green : Colors.red;
          return DataRow(
            cells: [
              DataCell(Text(h.symbol)),
              DataCell(Text(h.quantity.toStringAsFixed(4))),
              DataCell(Text('\$${h.averageCost.toStringAsFixed(2)}')),
              DataCell(Text(h.priceAvailable
                  ? '\$${h.currentPrice!.toStringAsFixed(2)}'
                  : 'N/A')),
              DataCell(
                Text(h.priceAvailable
                    ? '\$${h.marketValue!.toStringAsFixed(2)}'
                    : 'N/A'),
              ),
              DataCell(
                Text(
                  h.priceAvailable
                      ? '\$${h.unrealizedPnl!.toStringAsFixed(2)}'
                      : 'N/A',
                  style: h.priceAvailable ? TextStyle(color: pnlColor) : null,
                ),
              ),
              DataCell(
                Text(h.priceAvailable
                    ? '${h.weightPercent!.toStringAsFixed(1)}%'
                    : 'N/A'),
              ),
            ],
          );
        }).toList(),
      ),
    );
  }
}

import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/portfolio_report.dart';

/// Transaksi SELALU list kosong saat ini -- QuantEdge belum menyimpan
/// riwayat transaksi (lihat catatan di report_dto.py backend). Section
/// ini menampilkan status jujur "belum dilacak", bukan data palsu.
class ReportTransactionsSection extends StatelessWidget {
  final List<ReportTransactionItem> transactions;

  const ReportTransactionsSection({super.key, required this.transactions});

  @override
  Widget build(BuildContext context) {
    if (transactions.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 8),
        child: Text(
          'Transaction history is not currently tracked by QuantEdge.',
          style: AppTypography.metricSubLabel,
        ),
      );
    }

    const mono = TextStyle(
        fontFamily: 'monospace', color: AppColors.textSecondary, fontSize: 12);

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        headingRowHeight: 36,
        dataRowMinHeight: 36,
        dataRowMaxHeight: 40,
        headingTextStyle: AppTypography.cardLabel,
        columns: const [
          DataColumn(label: Text('Date')),
          DataColumn(label: Text('Symbol')),
          DataColumn(label: Text('Side')),
          DataColumn(label: Text('Quantity'), numeric: true),
          DataColumn(label: Text('Price'), numeric: true),
          DataColumn(label: Text('Value'), numeric: true),
        ],
        rows: transactions
            .map(
              (t) => DataRow(
                cells: [
                  DataCell(Text(t.date, style: mono)),
                  DataCell(Text(t.symbol,
                      style: AppTypography.metricValue.copyWith(fontSize: 13))),
                  DataCell(Text(
                    t.side,
                    style: TextStyle(
                      fontFamily: 'monospace',
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: t.side.toUpperCase() == 'BUY'
                          ? AppColors.positive
                          : AppColors.negative,
                    ),
                  )),
                  DataCell(Text(t.quantity.toStringAsFixed(4), style: mono)),
                  DataCell(
                      Text('\$${t.price.toStringAsFixed(2)}', style: mono)),
                  DataCell(
                      Text('\$${t.value.toStringAsFixed(2)}', style: mono)),
                ],
              ),
            )
            .toList(),
      ),
    );
  }
}

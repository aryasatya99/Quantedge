import 'package:flutter/material.dart';

import '../../domain/portfolio_report.dart';

class ReportAllocationSection extends StatelessWidget {
  final List<ReportAllocationItem> allocation;

  const ReportAllocationSection({super.key, required this.allocation});

  static const List<Color> _barColors = [
    Colors.blue,
    Colors.purple,
    Colors.teal,
    Colors.orange,
    Colors.pink,
    Colors.indigo,
  ];

  @override
  Widget build(BuildContext context) {
    if (allocation.isEmpty) {
      return const Text('No allocation data available.');
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: allocation.asMap().entries.map((entry) {
        final index = entry.key;
        final item = entry.value;
        final color = _barColors[index % _barColors.length];

        return Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(item.symbol,
                      style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text('${item.weightPercent.toStringAsFixed(1)}%'),
                ],
              ),
              const SizedBox(height: 4),
              ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: LinearProgressIndicator(
                  value: (item.weightPercent / 100).clamp(0.0, 1.0),
                  minHeight: 8,
                  backgroundColor:
                      Theme.of(context).colorScheme.surfaceContainerHighest,
                  valueColor: AlwaysStoppedAnimation<Color>(color),
                ),
              ),
            ],
          ),
        );
      }).toList(),
    );
  }
}

import 'package:flutter/material.dart';

import '../theme/app_spacing.dart';

/// Reusable responsive grid for `KpiCard`s (LayoutBuilder + Wrap with
/// equal-width columns) -- this exact breakpoint pattern repeats
/// between Dashboard's `DashboardKpiGrid` and Portfolio, extracted
/// here to avoid duplicating the column math. Dashboard's own grid is
/// left untouched (out of scope for this change).
class KpiGrid extends StatelessWidget {
  final List<Widget> cards;
  final int maxColumns;

  const KpiGrid({super.key, required this.cards, this.maxColumns = 4});

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth >= 900
            ? maxColumns
            : (constraints.maxWidth >= 560 ? (maxColumns / 2).ceil() : 1);
        final gap = AppSpacing.md;
        final cardWidth =
            (constraints.maxWidth - gap * (columns - 1)) / columns;

        return Wrap(
          spacing: gap,
          runSpacing: gap,
          children: cards
              .map((card) => SizedBox(width: cardWidth, child: card))
              .toList(),
        );
      },
    );
  }
}

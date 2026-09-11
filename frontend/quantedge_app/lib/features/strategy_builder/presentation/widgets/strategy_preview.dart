import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/strategy_definition.dart';

/// Representasi human-readable dari strategy yang sedang dibangun --
/// "BUY when SMA(20) > SMA(50) AND RSI(14) < 30". Restyled onto
/// `SectionCard`/`AppTypography` (Strategy Builder Phase A visual
/// polish) -- `describe()` text generation logic is UNCHANGED.
class StrategyPreview extends StatelessWidget {
  final ConditionGroup entryRule;
  final ConditionGroup exitRule;
  final PositionSizing positionSizing;

  const StrategyPreview({
    super.key,
    required this.entryRule,
    required this.exitRule,
    required this.positionSizing,
  });

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'Strategy Preview',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _PreviewRow(
            label: 'BUY when',
            textKey: const Key('strategyPreviewEntryText'),
            value: entryRule.describe(),
            valueColor: AppColors.positive,
          ),
          const SizedBox(height: AppSpacing.md),
          _PreviewRow(
            label: 'SELL when',
            textKey: const Key('strategyPreviewExitText'),
            value: exitRule.describe(),
            valueColor: AppColors.negative,
          ),
          const SizedBox(height: AppSpacing.md),
          _PreviewRow(
            label: 'Position Size',
            textKey: const Key('strategyPreviewPositionSizingText'),
            value: '${positionSizing.value} ${positionSizing.type.label}',
            valueColor: AppColors.textPrimary,
          ),
        ],
      ),
    );
  }
}

class _PreviewRow extends StatelessWidget {
  final String label;
  final Key textKey;
  final String value;
  final Color valueColor;

  const _PreviewRow({
    required this.label,
    required this.textKey,
    required this.value,
    required this.valueColor,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: AppTypography.cardLabel),
        const SizedBox(height: 2),
        Text(
          value,
          key: textKey,
          style: AppTypography.metricValue
              .copyWith(fontSize: 14, color: valueColor),
        ),
      ],
    );
  }
}

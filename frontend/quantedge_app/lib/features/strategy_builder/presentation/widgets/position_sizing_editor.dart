import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/strategy_definition.dart';
import 'strategy_form_field_decoration.dart';

/// Position-sizing control -- restyled onto AppColors/AppSpacing/
/// AppTypography (visual polish only, see Strategy Builder Phase A).
/// `Wrap` (not a fixed `Row`) so the type dropdown and value field
/// drop to their own line at narrow widths instead of being squeezed.
class PositionSizingEditor extends StatelessWidget {
  final PositionSizing positionSizing;
  final ValueChanged<PositionSizing> onChanged;

  const PositionSizingEditor({
    super.key,
    required this.positionSizing,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: AppSpacing.md,
      runSpacing: AppSpacing.sm,
      crossAxisAlignment: WrapCrossAlignment.end,
      children: [
        SizedBox(
          width: 240,
          child: DropdownButtonFormField<PositionSizingType>(
            key: const Key('positionSizingTypeDropdown'),
            value: positionSizing.type,
            isDense: true,
            isExpanded: true,
            dropdownColor: AppColors.surfaceElevated,
            style: AppTypography.metricValue.copyWith(fontSize: 13),
            decoration: strategyFieldDecoration(label: 'Sizing Method'),
            items: PositionSizingType.values
                .map((t) => DropdownMenuItem(value: t, child: Text(t.label)))
                .toList(),
            onChanged: (type) {
              if (type == null) return;
              onChanged(
                  PositionSizing(type: type, value: positionSizing.value));
            },
          ),
        ),
        SizedBox(
          width: 140,
          child: TextFormField(
            key: const Key('positionSizingValueField'),
            initialValue: positionSizing.value.toString(),
            style: AppTypography.metricValue.copyWith(fontSize: 13),
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: strategyFieldDecoration(label: 'Value'),
            onChanged: (value) {
              final parsed = double.tryParse(value);
              if (parsed == null) return;
              onChanged(
                  PositionSizing(type: positionSizing.type, value: parsed));
            },
          ),
        ),
      ],
    );
  }
}

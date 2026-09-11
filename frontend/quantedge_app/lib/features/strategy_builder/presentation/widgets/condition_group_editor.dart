import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/ml_model_summary.dart';
import '../../domain/strategy_definition.dart';
import 'condition_row.dart';
import 'strategy_form_field_decoration.dart';

/// Editor untuk satu ConditionGroup: AND/OR selector + daftar condition
/// + tombol tambah. Level ini SATU LEVEL (flat) -- domain model
/// mendukung nested group, tapi UI sengaja dibatasi satu level supaya
/// tidak over-engineered (lihat brief task bagian 5).
class ConditionGroupEditor extends StatelessWidget {
  final String groupKey;
  final ConditionGroup group;
  final ValueChanged<ConditionGroup> onChanged;
  final AsyncValue<List<MLModelSummary>> mlModelsAsync;
  final VoidCallback? onRetryLoadMlModels;

  const ConditionGroupEditor({
    super.key,
    required this.groupKey,
    required this.group,
    required this.onChanged,
    required this.mlModelsAsync,
    this.onRetryLoadMlModels,
  });

  void _updateCondition(int index, Condition condition) {
    final updated = [...group.conditions];
    updated[index] = condition;
    onChanged(ConditionGroup(
        operator: group.operator, conditions: updated, groups: group.groups));
  }

  void _removeCondition(int index) {
    final updated = [...group.conditions]..removeAt(index);
    onChanged(ConditionGroup(
        operator: group.operator, conditions: updated, groups: group.groups));
  }

  void _addCondition() {
    final updated = [
      ...group.conditions,
      Condition(
        left: Operand.indicatorOperand(IndicatorType.sma, 20),
        operator: ComparisonOperator.greaterThan,
        right: Operand.indicatorOperand(IndicatorType.sma, 50),
      ),
    ];
    onChanged(ConditionGroup(
        operator: group.operator, conditions: updated, groups: group.groups));
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Text('Combine with', style: AppTypography.cardLabel),
            const SizedBox(width: AppSpacing.sm),
            SizedBox(
              width: 120,
              child: DropdownButtonFormField<LogicalOperator>(
                key: Key('${groupKey}LogicalOperator'),
                value: group.operator,
                isDense: true,
                isExpanded: true,
                dropdownColor: AppColors.surfaceElevated,
                style: AppTypography.metricValue.copyWith(fontSize: 13),
                decoration: strategyFieldDecoration(),
                items: LogicalOperator.values
                    .map((op) =>
                        DropdownMenuItem(value: op, child: Text(op.value)))
                    .toList(),
                onChanged: (operator) {
                  if (operator == null) return;
                  onChanged(ConditionGroup(
                    operator: operator,
                    conditions: group.conditions,
                    groups: group.groups,
                  ));
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.md),
        for (int i = 0; i < group.conditions.length; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: AppSpacing.sm),
            child: ConditionRow(
              key: Key('${groupKey}Condition_$i'),
              keyPrefix: '${groupKey}_$i',
              condition: group.conditions[i],
              onChanged: (c) => _updateCondition(i, c),
              onRemove: () => _removeCondition(i),
              mlModelsAsync: mlModelsAsync,
              onRetryLoadMlModels: onRetryLoadMlModels,
            ),
          ),
        OutlinedButton.icon(
          key: Key('${groupKey}AddConditionButton'),
          style: OutlinedButton.styleFrom(
            foregroundColor: AppColors.accentBlue,
            side: const BorderSide(color: AppColors.border),
          ),
          onPressed: _addCondition,
          icon: const Icon(Icons.add, size: 16),
          label: const Text('Add Condition'),
        ),
      ],
    );
  }
}

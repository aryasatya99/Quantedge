import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/ml_model_summary.dart';
import '../../domain/strategy_definition.dart';
import 'operand_editor.dart';
import 'strategy_form_field_decoration.dart';

/// Satu baris condition lengkap: left operand, operator, right operand,
/// dan tombol hapus.
class ConditionRow extends StatelessWidget {
  final Condition condition;
  final ValueChanged<Condition> onChanged;
  final VoidCallback onRemove;
  final String keyPrefix;
  final AsyncValue<List<MLModelSummary>> mlModelsAsync;
  final VoidCallback? onRetryLoadMlModels;

  const ConditionRow({
    super.key,
    required this.condition,
    required this.onChanged,
    required this.onRemove,
    required this.keyPrefix,
    required this.mlModelsAsync,
    this.onRetryLoadMlModels,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surfaceElevated,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(8),
      ),
      padding: const EdgeInsets.all(AppSpacing.md),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final isNarrow = constraints.maxWidth < 480;
          final operatorField = SizedBox(
            width: isNarrow ? null : 110,
            child: DropdownButtonFormField<ComparisonOperator>(
              key: Key('conditionOperator_$keyPrefix'),
              value: condition.operator,
              isDense: true,
              isExpanded: true,
              dropdownColor: AppColors.surfaceElevated,
              style: AppTypography.metricValue.copyWith(fontSize: 13),
              decoration:
                  strategyFieldDecoration(label: isNarrow ? 'Operator' : null),
              items: ComparisonOperator.values
                  .map((op) =>
                      DropdownMenuItem(value: op, child: Text(op.label)))
                  .toList(),
              onChanged: (operator) {
                if (operator == null) return;
                onChanged(Condition(
                    left: condition.left,
                    operator: operator,
                    right: condition.right));
              },
            ),
          );
          final removeButton = IconButton(
            key: Key('conditionRemoveButton_$keyPrefix'),
            icon: const Icon(Icons.close, size: 18, color: AppColors.textMuted),
            tooltip: 'Remove condition',
            onPressed: onRemove,
          );

          final leftOperand = _buildLeftOperand();
          final rightOperand = _buildRightOperand();

          if (isNarrow) {
            return Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Expanded(
                      child:
                          Text('CONDITION', style: AppTypography.sectionLabel),
                    ),
                    removeButton,
                  ],
                ),
                leftOperand,
                const SizedBox(height: AppSpacing.sm),
                operatorField,
                const SizedBox(height: AppSpacing.sm),
                rightOperand,
              ],
            );
          }

          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: leftOperand),
              const SizedBox(width: AppSpacing.sm),
              Padding(
                padding: const EdgeInsets.only(top: AppSpacing.xs),
                child: operatorField,
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(child: rightOperand),
              removeButton,
            ],
          );
        },
      ),
    );
  }

  Widget _buildLeftOperand() {
    return OperandEditor(
      key: Key('conditionLeftOperand_$keyPrefix'),
      typeDropdownKey: Key('conditionLeftType_$keyPrefix'),
      indicatorDropdownKey: Key('conditionLeftIndicator_$keyPrefix'),
      periodFieldKey: Key('conditionLeftPeriod_$keyPrefix'),
      constantFieldKey: Key('conditionLeftConstant_$keyPrefix'),
      mlModelPickerKey: Key('conditionLeftMlModelPicker_$keyPrefix'),
      mlModelsLoadingKey: Key('conditionLeftMlModelsLoading_$keyPrefix'),
      mlModelsEmptyKey: Key('conditionLeftMlModelsEmpty_$keyPrefix'),
      mlModelsErrorKey: Key('conditionLeftMlModelsError_$keyPrefix'),
      mlModelsRetryButtonKey: Key('conditionLeftMlModelsRetry_$keyPrefix'),
      mlModelDetailLoadingKey:
          Key('conditionLeftMlModelDetailLoading_$keyPrefix'),
      mlModelDetailErrorKey: Key('conditionLeftMlModelDetailError_$keyPrefix'),
      mlModelDetailRetryButtonKey:
          Key('conditionLeftMlModelDetailRetry_$keyPrefix'),
      mlModelDetailContentKey:
          Key('conditionLeftMlModelDetailContent_$keyPrefix'),
      mlSignalLiteralDropdownKey:
          Key('conditionLeftMlSignalLiteral_$keyPrefix'),
      operand: condition.left,
      mlModelsAsync: mlModelsAsync,
      onRetryLoadMlModels: onRetryLoadMlModels,
      onChanged: (left) => onChanged(Condition(
        left: left,
        operator: condition.operator,
        right: condition.right,
      )),
    );
  }

  Widget _buildRightOperand() {
    return OperandEditor(
      key: Key('conditionRightOperand_$keyPrefix'),
      typeDropdownKey: Key('conditionRightType_$keyPrefix'),
      indicatorDropdownKey: Key('conditionRightIndicator_$keyPrefix'),
      periodFieldKey: Key('conditionRightPeriod_$keyPrefix'),
      constantFieldKey: Key('conditionRightConstant_$keyPrefix'),
      mlModelPickerKey: Key('conditionRightMlModelPicker_$keyPrefix'),
      mlModelsLoadingKey: Key('conditionRightMlModelsLoading_$keyPrefix'),
      mlModelsEmptyKey: Key('conditionRightMlModelsEmpty_$keyPrefix'),
      mlModelsErrorKey: Key('conditionRightMlModelsError_$keyPrefix'),
      mlModelsRetryButtonKey: Key('conditionRightMlModelsRetry_$keyPrefix'),
      mlModelDetailLoadingKey:
          Key('conditionRightMlModelDetailLoading_$keyPrefix'),
      mlModelDetailErrorKey: Key('conditionRightMlModelDetailError_$keyPrefix'),
      mlModelDetailRetryButtonKey:
          Key('conditionRightMlModelDetailRetry_$keyPrefix'),
      mlModelDetailContentKey:
          Key('conditionRightMlModelDetailContent_$keyPrefix'),
      mlSignalLiteralDropdownKey:
          Key('conditionRightMlSignalLiteral_$keyPrefix'),
      operand: condition.right,
      mlModelsAsync: mlModelsAsync,
      onRetryLoadMlModels: onRetryLoadMlModels,
      onChanged: (right) => onChanged(Condition(
        left: condition.left,
        operator: condition.operator,
        right: right,
      )),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/ml_model_summary.dart';
import '../../domain/strategy_definition.dart';
import '../providers/strategy_provider.dart';
import 'ml_model_detail_card.dart';
import 'strategy_form_field_decoration.dart';

/// Editor untuk satu Operand (kiri/kanan sebuah condition) -- pilih
/// type (Indicator/Price/Constant/ML Signal/ML Probability/ML Signal
/// Value) lalu field yang relevan. ML Signal/ML Probability
/// mereferensikan model yang SUDAH dilatih lewat ML Signal Engine
/// (POST /ml/train) -- dipilih dari model registry (GET /ml/models,
/// lihat mlModelsAsync), TIDAK PERNAH diketik manual & TIDAK PERNAH
/// melatih model baru dari sini. `model_name` tetap opsional (pilih
/// "Default model" = null). Setelah model dipilih, kartu ringkas
/// metrik evaluasi (GET /ml/models/{symbol}/{model_name}, lihat
/// mlModelDetailProvider) ditampilkan di bawah picker -- widget ini
/// jadi ConsumerWidget khusus untuk itu, TIDAK PERNAH memanggil HTTP
/// langsung (selalu lewat provider/repository yang sudah ada).
class OperandEditor extends ConsumerWidget {
  final Operand operand;
  final ValueChanged<Operand> onChanged;
  final AsyncValue<List<MLModelSummary>> mlModelsAsync;
  final VoidCallback? onRetryLoadMlModels;
  final Key? typeDropdownKey;
  final Key? indicatorDropdownKey;
  final Key? periodFieldKey;
  final Key? constantFieldKey;
  final Key? mlModelPickerKey;
  final Key? mlModelsLoadingKey;
  final Key? mlModelsEmptyKey;
  final Key? mlModelsErrorKey;
  final Key? mlModelsRetryButtonKey;
  final Key? mlModelDetailLoadingKey;
  final Key? mlModelDetailErrorKey;
  final Key? mlModelDetailRetryButtonKey;
  final Key? mlModelDetailContentKey;
  final Key? mlSignalLiteralDropdownKey;

  const OperandEditor({
    super.key,
    required this.operand,
    required this.onChanged,
    required this.mlModelsAsync,
    this.onRetryLoadMlModels,
    this.typeDropdownKey,
    this.indicatorDropdownKey,
    this.periodFieldKey,
    this.constantFieldKey,
    this.mlModelPickerKey,
    this.mlModelsLoadingKey,
    this.mlModelsEmptyKey,
    this.mlModelsErrorKey,
    this.mlModelsRetryButtonKey,
    this.mlModelDetailLoadingKey,
    this.mlModelDetailErrorKey,
    this.mlModelDetailRetryButtonKey,
    this.mlModelDetailContentKey,
    this.mlSignalLiteralDropdownKey,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        SizedBox(
          width: 160,
          child: DropdownButtonFormField<OperandType>(
            key: typeDropdownKey,
            value: operand.type,
            isDense: true,
            isExpanded: true,
            dropdownColor: AppColors.surfaceElevated,
            style: AppTypography.metricValue.copyWith(fontSize: 13),
            decoration: strategyFieldDecoration(label: 'Type'),
            items: OperandType.values
                .map((t) =>
                    DropdownMenuItem(value: t, child: Text(_typeLabel(t))))
                .toList(),
            onChanged: (type) {
              if (type == null) return;
              onChanged(_defaultFor(type));
            },
          ),
        ),
        const SizedBox(height: AppSpacing.sm),
        if (operand.type == OperandType.indicator) _buildIndicatorFields(),
        if (operand.type == OperandType.constant) _buildConstantField(),
        if (operand.type == OperandType.mlSignal ||
            operand.type == OperandType.mlProbability)
          _buildMlModelPicker(ref),
        if (operand.type == OperandType.mlSignalLiteral)
          _buildMlSignalLiteralField(),
      ],
    );
  }

  Widget _buildIndicatorFields() {
    return Wrap(
      spacing: AppSpacing.sm,
      runSpacing: AppSpacing.sm,
      children: [
        SizedBox(
          width: 120,
          child: DropdownButtonFormField<IndicatorType>(
            key: indicatorDropdownKey,
            value: operand.indicator ?? IndicatorType.sma,
            isDense: true,
            isExpanded: true,
            dropdownColor: AppColors.surfaceElevated,
            style: AppTypography.metricValue.copyWith(fontSize: 13),
            decoration: strategyFieldDecoration(label: 'Indicator'),
            items: IndicatorType.values
                .map((i) => DropdownMenuItem(value: i, child: Text(i.value)))
                .toList(),
            onChanged: (indicator) {
              if (indicator == null) return;
              onChanged(
                  Operand.indicatorOperand(indicator, operand.period ?? 20));
            },
          ),
        ),
        SizedBox(
          width: 80,
          child: TextFormField(
            key: periodFieldKey,
            initialValue: (operand.period ?? 20).toString(),
            style: AppTypography.metricValue.copyWith(fontSize: 13),
            keyboardType: TextInputType.number,
            decoration: strategyFieldDecoration(label: 'Period'),
            onChanged: (value) {
              final period = int.tryParse(value);
              if (period == null) return;
              onChanged(Operand.indicatorOperand(
                  operand.indicator ?? IndicatorType.sma, period));
            },
          ),
        ),
      ],
    );
  }

  Widget _buildConstantField() {
    return SizedBox(
      width: 120,
      child: TextFormField(
        key: constantFieldKey,
        initialValue: (operand.constantValue ?? 0).toString(),
        style: AppTypography.metricValue.copyWith(fontSize: 13),
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        decoration: strategyFieldDecoration(label: 'Value'),
        onChanged: (value) {
          final parsed = double.tryParse(value);
          if (parsed == null) return;
          onChanged(Operand.constant(parsed));
        },
      ),
    );
  }

  Widget _buildMlModelPicker(WidgetRef ref) {
    return mlModelsAsync.when(
      loading: () => Text(
        'Loading models...',
        key: mlModelsLoadingKey,
        style: AppTypography.metricSubLabel,
      ),
      error: (error, stackTrace) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            'Unable to load ML models.',
            key: mlModelsErrorKey,
            style: const TextStyle(color: AppColors.negative, fontSize: 12),
          ),
          TextButton(
            key: mlModelsRetryButtonKey,
            onPressed: onRetryLoadMlModels,
            child: const Text('Retry'),
          ),
        ],
      ),
      data: (models) {
        if (models.isEmpty) {
          return Text(
            'No trained ML models available. Train a model first.',
            key: mlModelsEmptyKey,
            style: AppTypography.metricSubLabel,
          );
        }

        final names = models.map((m) => m.modelName).toSet().toList()..sort();
        final currentValue =
            names.contains(operand.modelName) ? operand.modelName : null;
        // Model YANG SEDANG dipilih -- dipakai untuk kartu detail di bawah
        // picker. null kalau "Default model" dipilih (TIDAK memicu request
        // detail apa pun, lihat brief task poin 9).
        final selectedSummary = currentValue == null
            ? null
            : models.where((m) => m.modelName == currentValue).firstOrNull;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            SizedBox(
              width: 240,
              child: DropdownButtonFormField<String?>(
                key: mlModelPickerKey,
                value: currentValue,
                isDense: true,
                isExpanded: true,
                dropdownColor: AppColors.surfaceElevated,
                decoration: strategyFieldDecoration(label: 'Trained Model'),
                hint: const Text('Select trained model',
                    style: TextStyle(fontSize: 12)),
                items: [
                  const DropdownMenuItem<String?>(
                      value: null, child: Text('Default model')),
                  ...models.map(
                    (model) => DropdownMenuItem<String?>(
                      value: model.modelName,
                      child: Text(
                        '${model.modelName}  ·  v${model.modelVersion} · ${_formatDatePart(model.trainedAt)}',
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                            fontSize: 12, fontFamily: 'monospace'),
                      ),
                    ),
                  ),
                ],
                onChanged: (modelName) {
                  final updated = operand.type == OperandType.mlSignal
                      ? Operand.mlSignal(modelName: modelName)
                      : Operand.mlProbability(modelName: modelName);
                  onChanged(updated);
                },
              ),
            ),
            if (selectedSummary != null) ...[
              const SizedBox(height: AppSpacing.sm),
              SizedBox(
                width: 300,
                child: MLModelDetailCard(
                  key: ValueKey(
                    'mlModelDetail_${selectedSummary.symbol}_${selectedSummary.modelName}',
                  ),
                  detailAsync: ref.watch(
                    mlModelDetailProvider(
                      (
                        symbol: selectedSummary.symbol,
                        modelName: selectedSummary.modelName
                      ),
                    ),
                  ),
                  onRetry: () => ref.invalidate(
                    mlModelDetailProvider(
                      (
                        symbol: selectedSummary.symbol,
                        modelName: selectedSummary.modelName
                      ),
                    ),
                  ),
                  loadingKey: mlModelDetailLoadingKey,
                  errorKey: mlModelDetailErrorKey,
                  retryButtonKey: mlModelDetailRetryButtonKey,
                  contentKey: mlModelDetailContentKey,
                ),
              ),
            ],
          ],
        );
      },
    );
  }

  Widget _buildMlSignalLiteralField() {
    return SizedBox(
      width: 120,
      child: DropdownButtonFormField<MLSignalType>(
        key: mlSignalLiteralDropdownKey,
        value: operand.mlSignalLiteral ?? MLSignalType.buy,
        isDense: true,
        isExpanded: true,
        dropdownColor: AppColors.surfaceElevated,
        style: AppTypography.metricValue.copyWith(fontSize: 13),
        decoration: strategyFieldDecoration(label: 'ML Value'),
        items: MLSignalType.values
            .map((s) => DropdownMenuItem(value: s, child: Text(s.value)))
            .toList(),
        onChanged: (signal) {
          if (signal == null) return;
          onChanged(Operand.mlSignalLiteralValue(signal));
        },
      ),
    );
  }

  static String _formatDatePart(String isoTimestamp) {
    // Format tanggal manual (bukan intl) -- konsisten dengan pola
    // StrategyRepository._formatDate di file lain project ini.
    final datePart = isoTimestamp.split('T').first;
    return datePart;
  }

  static Operand _defaultFor(OperandType type) {
    switch (type) {
      case OperandType.indicator:
        return Operand.indicatorOperand(IndicatorType.sma, 20);
      case OperandType.priceField:
        return Operand.price();
      case OperandType.constant:
        return Operand.constant(0);
      case OperandType.mlSignal:
        return Operand.mlSignal();
      case OperandType.mlProbability:
        return Operand.mlProbability();
      case OperandType.mlSignalLiteral:
        return Operand.mlSignalLiteralValue(MLSignalType.buy);
    }
  }

  static String _typeLabel(OperandType type) {
    switch (type) {
      case OperandType.indicator:
        return 'Indicator';
      case OperandType.priceField:
        return 'Price';
      case OperandType.constant:
        return 'Value';
      case OperandType.mlSignal:
        return 'ML Signal';
      case OperandType.mlProbability:
        return 'ML Prob';
      case OperandType.mlSignalLiteral:
        return 'ML Value';
    }
  }
}

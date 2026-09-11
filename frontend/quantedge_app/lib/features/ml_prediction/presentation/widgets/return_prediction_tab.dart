import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/ml_repository.dart';
import '../../domain/return_prediction_result.dart';
import '../providers/ml_provider.dart';

enum _DataSource { demo, real }

/// POST /ml/return-prediction (demo) / POST /ml/return-prediction/historical
/// (real) -- regresi return kontinu, TERPISAH dari klasifikasi arah
/// harga (lihat ClassificationTab). MSE/RMSE/MAE/R² SEPENUHNYA
/// dihitung backend, TIDAK dihitung ulang di sini.
class ReturnPredictionTab extends ConsumerStatefulWidget {
  const ReturnPredictionTab({super.key});

  @override
  ConsumerState<ReturnPredictionTab> createState() =>
      _ReturnPredictionTabState();
}

class _ReturnPredictionTabState extends ConsumerState<ReturnPredictionTab> {
  final _symbolController = TextEditingController(text: 'AAPL');
  bool _isLoading = false;
  bool _isComparing = false;
  ReturnPredictionResult? _result;
  List<ReturnPredictionResult>? _comparisonResults;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;
  String _modelType = 'xgboost';
  bool _tuneHyperparameters = false;

  @override
  void dispose() {
    _symbolController.dispose();
    super.dispose();
  }

  bool _validateRealModeInputs() {
    if (_dataSource == _DataSource.real) {
      final symbol = _symbolController.text.trim();
      if (symbol.isEmpty || _startDate == null || _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text('Isi symbol dan rentang tanggal terlebih dahulu.')),
        );
        return false;
      }
      if (!_startDate!.isBefore(_endDate!)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Start date harus sebelum end date.')),
        );
        return false;
      }
    }
    return true;
  }

  Future<void> _run() async {
    if (!_validateRealModeInputs()) return;

    setState(() {
      _isLoading = true;
      _error = null;
      _comparisonResults = null;
    });
    try {
      final repository = ref.read(mlRepositoryProvider);

      final result = _dataSource == _DataSource.real
          ? await repository.predictReturnFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              modelType: _modelType,
              tuneHyperparameters: _tuneHyperparameters,
            )
          : await _runDemo(repository);
      setState(() => _result = result);
    } on MlDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menjalankan prediksi return: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _compareModels() async {
    if (!_validateRealModeInputs()) return;

    setState(() {
      _isComparing = true;
      _error = null;
      _result = null;
    });
    try {
      final repository = ref.read(mlRepositoryProvider);

      final results = _dataSource == _DataSource.real
          ? await repository.compareReturnPredictionModelsFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              tuneHyperparameters: _tuneHyperparameters,
            )
          : await _runDemoComparison(repository);
      setState(() => _comparisonResults = results);
    } on MlDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal membandingkan model: $e');
    } finally {
      setState(() => _isComparing = false);
    }
  }

  Future<ReturnPredictionResult> _runDemo(MlRepository repository) async {
    final data = repository.generateSyntheticFeaturesAndPrices(numDays: 200);
    final targets = repository.deriveReturnsFromPrices(data.prices);
    // features[0..n-2] align with targets[0..n-2] (return realized
    // FROM day i TO day i+1) -- drop the last feature row (no future
    // target exists for it), matching backend's own anti-leakage
    // convention (never label a row using data outside the dataset).
    final features = data.features.sublist(0, targets.length);

    return repository.predictReturn(
      features: features,
      targetReturns: targets,
      featureNames: const ['prev_close', 'day_index'],
      modelType: _modelType,
      tuneHyperparameters: _tuneHyperparameters,
    );
  }

  Future<List<ReturnPredictionResult>> _runDemoComparison(
      MlRepository repository) async {
    final data = repository.generateSyntheticFeaturesAndPrices(numDays: 200);
    final targets = repository.deriveReturnsFromPrices(data.prices);
    final features = data.features.sublist(0, targets.length);

    return repository.compareReturnPredictionModels(
      features: features,
      targetReturns: targets,
      featureNames: const ['prev_close', 'day_index'],
      tuneHyperparameters: _tuneHyperparameters,
    );
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 800),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'XGBoost/Random Forest regression predicting the continuous return VALUE '
              '(not up/down direction) -- chronological train/test split.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('returnPredictionDataSourceSelector'),
                    segments: const [
                      ButtonSegment(
                          value: _DataSource.demo,
                          label: Text('Demo (synthetic)')),
                      ButtonSegment(
                          value: _DataSource.real,
                          label: Text('Real (historical)')),
                    ],
                    selected: {_dataSource},
                    onSelectionChanged: _isLoading
                        ? null
                        : (selection) =>
                            setState(() => _dataSource = selection.first),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Text(
                    _dataSource == _DataSource.demo
                        ? 'Demo uses synthetic features & prices (random walk) -- NOT real market data.'
                        : 'Features & targets are built by the backend from real historical prices '
                            'for the symbol and date range below.',
                    style: AppTypography.metricSubLabel,
                  ),
                  if (_dataSource == _DataSource.real) ...[
                    const SizedBox(height: AppSpacing.md),
                    HistoricalDataSelector(
                      symbolController: _symbolController,
                      startDate: _startDate,
                      endDate: _endDate,
                      enabled: !_isLoading,
                      onStartDateChanged: (d) => setState(() => _startDate = d),
                      onEndDateChanged: (d) => setState(() => _endDate = d),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.md),
                  DropdownButtonFormField<String>(
                    key: const Key('returnPredictionModelTypeDropdown'),
                    initialValue: _modelType,
                    decoration: const InputDecoration(labelText: 'Model'),
                    items: const [
                      DropdownMenuItem(
                          value: 'xgboost', child: Text('XGBoost')),
                      DropdownMenuItem(
                          value: 'random_forest', child: Text('Random Forest')),
                    ],
                    onChanged: (_isLoading || _isComparing)
                        ? null
                        : (value) =>
                            setState(() => _modelType = value ?? 'xgboost'),
                  ),
                  Material(
                    type: MaterialType.transparency,
                    child: CheckboxListTile(
                      key: const Key('returnPredictionTuneCheckbox'),
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      title:
                          const Text('Tune hyperparameters (TimeSeriesSplit)'),
                      value: _tuneHyperparameters,
                      onChanged: (_isLoading || _isComparing)
                          ? null
                          : (value) => setState(
                              () => _tuneHyperparameters = value ?? false),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  Row(
                    children: [
                      Expanded(
                        child: FilledButton(
                          key: const Key('returnPredictionRunButton'),
                          onPressed: (_isLoading || _isComparing) ? null : _run,
                          child: _isLoading
                              ? const SizedBox(
                                  height: 20,
                                  width: 20,
                                  child:
                                      CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Text('Run Return Prediction'),
                        ),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: OutlinedButton(
                          key: const Key('returnPredictionCompareModelsButton'),
                          onPressed: (_isLoading || _isComparing)
                              ? null
                              : _compareModels,
                          child: _isComparing
                              ? const SizedBox(
                                  height: 20,
                                  width: 20,
                                  child:
                                      CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Text('Compare Algorithms'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Container(
                key: const Key('returnPredictionError'),
                padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.md, vertical: AppSpacing.sm),
                decoration: BoxDecoration(
                  color: AppColors.negative.withValues(alpha: 0.08),
                  border: const Border(
                      left: BorderSide(color: AppColors.negative, width: 3)),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Text(_error!,
                    style: const TextStyle(
                        color: AppColors.negative, fontSize: 12)),
              ),
            ],
            if (_result != null) ...[
              const SizedBox(height: AppSpacing.lg),
              _buildResult(context, _result!),
            ],
            if (_comparisonResults != null) ...[
              const SizedBox(height: AppSpacing.lg),
              _buildComparison(context, _comparisonResults!),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, ReturnPredictionResult result) {
    return Column(
      key: const Key('returnPredictionResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'MODEL EVALUATION',
          child: Column(
            children: [
              MetricRow(label: 'MSE', value: result.mse.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'RMSE', value: result.rmse.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'MAE', value: result.mae.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'R²', value: result.rSquared.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Train / Test Size',
                  value: '${result.trainSize} / ${result.testSize}'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'Model', value: result.modelType),
              if (result.bestHyperparameters != null) ...[
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                  label: 'Tuned Hyperparameters',
                  value: result.bestHyperparameters!.entries
                      .map((e) => '${e.key}=${e.value}')
                      .join(', '),
                ),
              ],
              if (result.featureNames != null) ...[
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                    label: 'Features', value: result.featureNames!.join(', ')),
              ],
            ],
          ),
        ),
        if (result.featureImportance != null) ...[
          const SizedBox(height: AppSpacing.lg),
          SectionCard(
            key: const Key('returnPredictionFeatureImportance'),
            title: 'FEATURE IMPORTANCE',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  '"Importance" reflects model contribution, not a causal driver of returns.',
                  style: AppTypography.metricSubLabel,
                ),
                const SizedBox(height: AppSpacing.md),
                for (final e
                    in result.featureImportance!.entries.toList()
                      ..sort((a, b) => b.value.compareTo(a.value)))
                  Padding(
                    padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                    child: MetricRow(
                        label: e.key, value: e.value.toStringAsFixed(4)),
                  ),
              ],
            ),
          ),
        ],
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'PREDICTED VS ACTUAL RETURN',
          child: SizedBox(
            height: 240,
            child: _PredictedVsActualChart(
              predictions: result.predictions,
              actuals: result.actualReturns,
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildComparison(
      BuildContext context, List<ReturnPredictionResult> results) {
    return Column(
      key: const Key('returnPredictionComparisonResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'MODEL COMPARISON',
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DataTable(
              headingRowHeight: 36,
              dataRowMinHeight: 40,
              dataRowMaxHeight: 44,
              headingTextStyle: AppTypography.cardLabel,
              columns: const [
                DataColumn(label: Text('Model')),
                DataColumn(label: Text('MAE'), numeric: true),
                DataColumn(label: Text('RMSE'), numeric: true),
                DataColumn(label: Text('R²'), numeric: true),
              ],
              rows: results
                  .map(
                    (r) => DataRow(
                      cells: [
                        DataCell(Text(r.modelType,
                            style: AppTypography.metricValue
                                .copyWith(fontSize: 13))),
                        DataCell(Text(
                          r.mae.toStringAsFixed(6),
                          style: const TextStyle(
                              fontFamily: 'monospace',
                              color: AppColors.textSecondary,
                              fontSize: 12),
                        )),
                        DataCell(Text(
                          r.rmse.toStringAsFixed(6),
                          style: const TextStyle(
                              fontFamily: 'monospace',
                              color: AppColors.textSecondary,
                              fontSize: 12),
                        )),
                        DataCell(Text(
                          r.rSquared.toStringAsFixed(4),
                          style: const TextStyle(
                              fontFamily: 'monospace',
                              color: AppColors.accentBlue,
                              fontSize: 12,
                              fontWeight: FontWeight.w600),
                        )),
                      ],
                    ),
                  )
                  .toList(),
            ),
          ),
        ),
      ],
    );
  }
}

/// Chart garis Predicted vs Actual -- reuse `fl_chart` (SAMA library
/// yang sudah dipakai EquityCurveChart), TIDAK ADA library chart kedua.
class _PredictedVsActualChart extends StatelessWidget {
  final List<double> predictions;
  final List<double> actuals;

  const _PredictedVsActualChart(
      {required this.predictions, required this.actuals});

  @override
  Widget build(BuildContext context) {
    final predictedSpots = predictions
        .asMap()
        .entries
        .map((e) => FlSpot(e.key.toDouble(), e.value))
        .toList();
    final actualSpots = actuals
        .asMap()
        .entries
        .map((e) => FlSpot(e.key.toDouble(), e.value))
        .toList();

    return LineChart(
      LineChartData(
        gridData: const FlGridData(show: true),
        titlesData: const FlTitlesData(
          topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
          rightTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
        ),
        borderData: FlBorderData(show: true),
        lineBarsData: [
          LineChartBarData(
            spots: actualSpots,
            isCurved: false,
            color: Theme.of(context).colorScheme.primary,
            barWidth: 2,
            dotData: const FlDotData(show: false),
          ),
          LineChartBarData(
            spots: predictedSpots,
            isCurved: false,
            color: Theme.of(context).colorScheme.error,
            barWidth: 2,
            dotData: const FlDotData(show: false),
          ),
        ],
      ),
    );
  }
}

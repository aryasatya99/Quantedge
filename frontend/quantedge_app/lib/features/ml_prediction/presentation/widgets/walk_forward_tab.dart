import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../../core/widgets/trade_table.dart';
import '../../../backtesting/presentation/widgets/equity_curve_chart.dart';
import '../../data/ml_repository.dart';
import '../../domain/walk_forward_result.dart';
import '../providers/ml_provider.dart';

enum _DataSource { demo, real }

/// POST /ml/return-prediction/walk-forward (demo) / POST
/// /ml/return-prediction/walk-forward/historical (real) -- retraining
/// periodik + prediksi out-of-sample; posisi yang dihasilkan mengalir
/// lewat BacktestingService backend yang sudah ada. TIDAK ADA equity
/// curve/trade engine kedua di Flutter.
class WalkForwardTab extends ConsumerStatefulWidget {
  const WalkForwardTab({super.key});

  @override
  ConsumerState<WalkForwardTab> createState() => _WalkForwardTabState();
}

class _WalkForwardTabState extends ConsumerState<WalkForwardTab> {
  final _trainingWindowController = TextEditingController(text: '60');
  final _retrainEveryController = TextEditingController(text: '10');
  final _symbolController = TextEditingController(text: 'AAPL');
  bool _includeTrades = false;
  bool _isLoading = false;
  WalkForwardResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _trainingWindowController.dispose();
    _retrainEveryController.dispose();
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _run() async {
    final trainingWindow = int.tryParse(_trainingWindowController.text);
    final retrainEvery = int.tryParse(_retrainEveryController.text);
    if (trainingWindow == null || retrainEvery == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Periksa kembali parameter yang diisi.')),
      );
      return;
    }

    if (_dataSource == _DataSource.real) {
      final symbol = _symbolController.text.trim();
      if (symbol.isEmpty || _startDate == null || _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text('Isi symbol dan rentang tanggal terlebih dahulu.')),
        );
        return;
      }
      if (!_startDate!.isBefore(_endDate!)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Start date harus sebelum end date.')),
        );
        return;
      }
    }

    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final repository = ref.read(mlRepositoryProvider);

      final result = _dataSource == _DataSource.real
          ? await repository.runWalkForwardFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              trainingWindow: trainingWindow,
              retrainEvery: retrainEvery,
              minTrainingObservations: 10,
              includeTrades: _includeTrades,
            )
          : await _runDemo(repository, trainingWindow, retrainEvery);
      setState(() => _result = result);
    } on MlDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menjalankan walk-forward: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<WalkForwardResult> _runDemo(
    MlRepository repository,
    int trainingWindow,
    int retrainEvery,
  ) async {
    final data = repository.generateSyntheticFeaturesAndPrices(numDays: 200);
    return repository.runWalkForward(
      features: data.features,
      prices: data.prices,
      trainingWindow: trainingWindow,
      retrainEvery: retrainEvery,
      minTrainingObservations: 10,
      includeTrades: _includeTrades,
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
              'Walk-forward: the model is periodically retrained using ONLY observations '
              'that have already occurred, predicting the next observation '
              '(out-of-sample).',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('walkForwardDataSourceSelector'),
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
                        ? 'Demo uses synthetic data -- NOT real market data.'
                        : 'Features & prices are built by the backend from real historical prices '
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
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          key: const Key('walkForwardTrainingWindowField'),
                          controller: _trainingWindowController,
                          decoration: const InputDecoration(
                              labelText: 'Training Window'),
                          keyboardType: TextInputType.number,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: TextField(
                          key: const Key('walkForwardRetrainEveryField'),
                          controller: _retrainEveryController,
                          decoration:
                              const InputDecoration(labelText: 'Retrain Every'),
                          keyboardType: TextInputType.number,
                        ),
                      ),
                    ],
                  ),
                  Material(
                    type: MaterialType.transparency,
                    child: CheckboxListTile(
                      key: const Key('walkForwardIncludeTradesCheckbox'),
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Include trade-level statistics'),
                      value: _includeTrades,
                      onChanged: (v) =>
                          setState(() => _includeTrades = v ?? false),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm),
                  FilledButton(
                    key: const Key('walkForwardRunButton'),
                    onPressed: _isLoading ? null : _run,
                    child: _isLoading
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Run Walk-Forward'),
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Container(
                key: const Key('walkForwardError'),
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
          ],
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, WalkForwardResult result) {
    return Column(
      key: const Key('walkForwardResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'ML PREDICTION QUALITY',
          child: Column(
            children: [
              MetricRow(label: 'MSE', value: result.mlMse?.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'RMSE', value: result.mlRmse?.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'MAE', value: result.mlMae?.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'R²', value: result.mlRSquared?.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Evaluable Predictions',
                value:
                    '${result.numEvaluablePredictions} / ${result.numPredictions}',
              ),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        LayoutBuilder(
          builder: (context, constraints) {
            final isWide = constraints.maxWidth >= 640;
            final backtest = SectionCard(
              title: 'BACKTEST RESULT',
              child: Column(
                children: [
                  MetricRow(
                      label: 'Total Return',
                      value:
                          '${(result.totalReturn * 100).toStringAsFixed(2)}%'),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(
                      label: 'Annualized Return',
                      value:
                          '${(result.annualizedReturn * 100).toStringAsFixed(2)}%'),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(
                      label: 'Volatility',
                      value:
                          '${(result.annualizedVolatility * 100).toStringAsFixed(2)}%'),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(
                      label: 'Sharpe Ratio',
                      value: result.sharpeRatio.toStringAsFixed(3)),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(
                    label: 'Max Drawdown',
                    value: '${(result.maxDrawdown * 100).toStringAsFixed(2)}%',
                    valueColor: AppColors.negative,
                  ),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(label: 'Trades', value: '${result.numTrades}'),
                  const Divider(color: AppColors.border, height: 24),
                  MetricRow(
                      label: 'Win Rate',
                      value: '${(result.winRate * 100).toStringAsFixed(2)}%'),
                ],
              ),
            );
            final equity = SectionCard(
              title: 'EQUITY CURVE',
              child: SizedBox(
                  height: 220,
                  child: EquityCurveChart(equityCurve: result.equityCurve)),
            );

            if (isWide) {
              return IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Expanded(child: backtest),
                    const SizedBox(width: AppSpacing.lg),
                    Expanded(child: equity),
                  ],
                ),
              );
            }
            return Column(children: [
              backtest,
              const SizedBox(height: AppSpacing.lg),
              equity
            ]);
          },
        ),
        if (result.trades != null) ...[
          const SizedBox(height: AppSpacing.lg),
          SectionCard(
            title: 'TRADES',
            child: TradeTable(trades: result.trades!, stats: result.tradeStats),
          ),
        ],
      ],
    );
  }
}

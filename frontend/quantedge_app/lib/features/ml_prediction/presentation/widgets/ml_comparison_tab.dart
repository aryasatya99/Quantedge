import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/ml_repository.dart';
import '../../domain/ml_comparison_result.dart';
import '../providers/ml_provider.dart';

enum _DataSource { demo, real }

/// POST /ml/return-prediction/compare (demo) / POST
/// /ml/return-prediction/compare/historical (real) -- ML walk-forward
/// strategy vs baseline Buy & Hold, dievaluasi pada periode/biaya yang
/// SAMA PERSIS (lihat StrategyComparisonService backend). Tabel
/// side-by-side murni menampilkan angka yang backend kembalikan --
/// TIDAK ADA "skor pemenang" yang dikarang.
class MlComparisonTab extends ConsumerStatefulWidget {
  const MlComparisonTab({super.key});

  @override
  ConsumerState<MlComparisonTab> createState() => _MlComparisonTabState();
}

class _MlComparisonTabState extends ConsumerState<MlComparisonTab> {
  final _symbolController = TextEditingController(text: 'AAPL');
  bool _isLoading = false;
  MlComparisonResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _run() async {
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
          ? await repository.compareToBaselineFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              trainingWindow: 60,
              retrainEvery: 10,
              minTrainingObservations: 10,
            )
          : await _runDemo(repository);
      setState(() => _result = result);
    } on MlDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menjalankan perbandingan: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<MlComparisonResult> _runDemo(MlRepository repository) async {
    final data = repository.generateSyntheticFeaturesAndPrices(numDays: 200);
    return repository.compareToBaseline(
      features: data.features,
      prices: data.prices,
      trainingWindow: 60,
      retrainEvery: 10,
      minTrainingObservations: 10,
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
              'Compares an ML walk-forward strategy against a Buy & Hold baseline, '
              'evaluated over the exact same period and costs.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('mlComparisonDataSourceSelector'),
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
                            'for the symbol and date range below -- the SAME data is used for both '
                            'sides (ML & Buy & Hold).',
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
                  FilledButton(
                    key: const Key('mlComparisonRunButton'),
                    onPressed: _isLoading ? null : _run,
                    child: _isLoading
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Run Comparison'),
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Container(
                key: const Key('mlComparisonError'),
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

  Widget _buildResult(BuildContext context, MlComparisonResult result) {
    final outcomeColor =
        result.mlOutperformed ? AppColors.positive : AppColors.negative;

    return Column(
      key: const Key('mlComparisonResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          padding: const EdgeInsets.all(AppSpacing.md),
          decoration: BoxDecoration(
            color: outcomeColor.withValues(alpha: 0.1),
            border: Border.all(color: outcomeColor.withValues(alpha: 0.3)),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Row(
            children: [
              Icon(
                result.mlOutperformed ? Icons.check_circle : Icons.cancel,
                color: outcomeColor,
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text(
                  result.mlOutperformed
                      ? 'ML strategy outperformed Buy & Hold on total return'
                      : 'ML strategy did NOT outperform Buy & Hold on total return',
                  style: const TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 13,
                      fontWeight: FontWeight.w600),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'ML VS BUY & HOLD',
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DataTable(
              headingRowHeight: 36,
              dataRowMinHeight: 40,
              dataRowMaxHeight: 44,
              headingTextStyle: AppTypography.cardLabel,
              columns: const [
                DataColumn(label: Text('Metric')),
                DataColumn(label: Text('ML'), numeric: true),
                DataColumn(label: Text('Buy & Hold'), numeric: true),
              ],
              rows: [
                _dataRow('Total Return', _pct(result.mlTotalReturn),
                    _pct(result.baselineTotalReturn)),
                _dataRow('Annualized Return', _pct(result.mlAnnualizedReturn),
                    _pct(result.baselineAnnualizedReturn)),
                _dataRow('Volatility', _pct(result.mlVolatility),
                    _pct(result.baselineVolatility)),
                _dataRow(
                    'Sharpe Ratio',
                    result.mlSharpeRatio.toStringAsFixed(3),
                    result.baselineSharpeRatio.toStringAsFixed(3)),
                _dataRow('Max Drawdown', _pct(result.mlMaxDrawdown),
                    _pct(result.baselineMaxDrawdown)),
                _dataRow('Trade Count', '${result.mlNumTrades}',
                    '${result.baselineNumTrades}'),
                _dataRow('Win Rate', _pct(result.mlWinRate),
                    _pct(result.baselineWinRate)),
              ],
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'DIFFERENCES (ML − BASELINE)',
          child: Column(
            children: [
              MetricRow(
                label: 'Return Difference',
                value: _pct(result.returnDifference),
                valueColor: AppColors.deltaColor(result.returnDifference),
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Sharpe Difference',
                value: result.sharpeDifference.toStringAsFixed(3),
                valueColor: AppColors.deltaColor(result.sharpeDifference),
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Drawdown Difference',
                value: _pct(result.drawdownDifference),
                valueColor: AppColors.deltaColor(result.drawdownDifference),
              ),
            ],
          ),
        ),
        if (result.mlMse != null) ...[
          const SizedBox(height: AppSpacing.lg),
          SectionCard(
            title: 'ML PREDICTION QUALITY',
            child: Column(
              children: [
                MetricRow(
                    label: 'MSE', value: result.mlMse!.toStringAsFixed(6)),
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                    label: 'RMSE', value: result.mlRmse?.toStringAsFixed(6)),
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                    label: 'MAE', value: result.mlMae?.toStringAsFixed(6)),
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                    label: 'R²', value: result.mlRSquared?.toStringAsFixed(4)),
              ],
            ),
          ),
        ],
      ],
    );
  }

  String _pct(double value) => '${(value * 100).toStringAsFixed(2)}%';

  DataRow _dataRow(String label, String ml, String baseline) {
    const mono = TextStyle(
        fontFamily: 'monospace', color: AppColors.textSecondary, fontSize: 12);
    return DataRow(
      cells: [
        DataCell(Text(label, style: AppTypography.cardLabel)),
        DataCell(Text(ml, style: mono)),
        DataCell(Text(baseline, style: mono)),
      ],
    );
  }
}

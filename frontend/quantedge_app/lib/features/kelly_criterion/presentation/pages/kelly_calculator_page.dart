import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/kelly_repository.dart';
import '../../domain/kelly_result.dart';
import '../providers/kelly_provider.dart';

enum _DataSource { demo, real }

class KellyCalculatorPage extends ConsumerStatefulWidget {
  const KellyCalculatorPage({super.key});

  @override
  ConsumerState<KellyCalculatorPage> createState() =>
      _KellyCalculatorPageState();
}

class _KellyCalculatorPageState extends ConsumerState<KellyCalculatorPage> {
  String _mode = 'binary';

  final _winProbController = TextEditingController(text: '0.6');
  final _winLossRatioController = TextEditingController(text: '1.0');
  final _expectedReturnController = TextEditingController(text: '0.08');
  final _varianceController = TextEditingController(text: '0.04');
  final _symbolController = TextEditingController(text: 'AAPL');

  bool _isLoading = false;
  KellyResult? _result;
  KellyHistoricalResult? _historicalResult;
  String? _error;
  // Real/Demo HANYA relevan untuk mode continuous -- backend POST
  // /kelly/historical tidak punya mode binary (tidak bisa diturunkan
  // dari deret return historis, lihat CalculateKellyFromHistoricalDataUseCase).
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _winProbController.dispose();
    _winLossRatioController.dispose();
    _expectedReturnController.dispose();
    _varianceController.dispose();
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _calculate() async {
    final useHistorical =
        _mode == 'continuous' && _dataSource == _DataSource.real;

    if (useHistorical) {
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
      _result = null;
      _historicalResult = null;
    });
    try {
      final repository = ref.read(kellyRepositoryProvider);

      if (useHistorical) {
        final result = await repository.calculateKellyFromHistoricalData(
          symbol: _symbolController.text.trim(),
          startDate: _startDate!,
          endDate: _endDate!,
        );
        setState(() => _historicalResult = result);
      } else {
        final result = _mode == 'binary'
            ? await repository.calculateBinaryKelly(
                winProbability: double.parse(_winProbController.text),
                winLossRatio: double.parse(_winLossRatioController.text),
              )
            : await repository.calculateContinuousKelly(
                expectedReturn: double.parse(_expectedReturnController.text),
                variance: double.parse(_varianceController.text),
              );
        setState(() => _result = result);
      }
    } on KellyDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menghitung: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: AppColors.background,
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 500),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Optimal Position Sizing',
                style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 16,
                    fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: AppSpacing.lg),
              SegmentedButton<String>(
                key: const Key('kellyModeSelector'),
                segments: const [
                  ButtonSegment(value: 'binary', label: Text('Binary Bet')),
                  ButtonSegment(
                      value: 'continuous', label: Text('Trading Return')),
                ],
                selected: {_mode},
                onSelectionChanged: (selection) {
                  setState(() {
                    _mode = selection.first;
                    // Real/Demo hanya relevan untuk continuous -- binary
                    // TIDAK punya endpoint historical (lihat komentar field).
                    if (_mode == 'binary') _dataSource = _DataSource.demo;
                  });
                },
              ),
              if (_mode == 'binary') ...[
                const SizedBox(height: 20),
                TextField(
                  controller: _winProbController,
                  decoration:
                      const InputDecoration(labelText: 'Win Probability (0-1)'),
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _winLossRatioController,
                  decoration:
                      const InputDecoration(labelText: 'Win/Loss Ratio (odds)'),
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                ),
              ] else ...[
                const SizedBox(height: 12),
                SegmentedButton<_DataSource>(
                  key: const Key('kellyDataSourceSelector'),
                  segments: const [
                    ButtonSegment(
                        value: _DataSource.demo, label: Text('Demo (manual)')),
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
                const SizedBox(height: 8),
                if (_dataSource == _DataSource.demo) ...[
                  Text(
                    'Expected return & variance diisi manual.',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _expectedReturnController,
                    decoration: const InputDecoration(
                        labelText: 'Expected Return (misal 0.08 = 8%)'),
                    keyboardType: const TextInputType.numberWithOptions(
                        decimal: true, signed: true),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _varianceController,
                    decoration: const InputDecoration(
                        labelText: 'Variance (misal 0.04)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                ] else ...[
                  Text(
                    'Expected return & variance PER-PERIODE DITURUNKAN backend dari harga '
                    'historis riil untuk symbol dan rentang tanggal di bawah ini.',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  const SizedBox(height: 12),
                  HistoricalDataSelector(
                    symbolController: _symbolController,
                    startDate: _startDate,
                    endDate: _endDate,
                    enabled: !_isLoading,
                    onStartDateChanged: (d) => setState(() => _startDate = d),
                    onEndDateChanged: (d) => setState(() => _endDate = d),
                  ),
                ],
              ],
              const SizedBox(height: 20),
              FilledButton(
                key: const Key('kellyCalculateButton'),
                onPressed: _isLoading ? null : _calculate,
                child: _isLoading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Hitung Kelly Fraction'),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Text(
                  _error!,
                  key: const Key('kellyErrorMessage'),
                  style: const TextStyle(color: AppColors.negative),
                ),
              if (_result != null)
                Container(
                  key: const Key('kellyResultCard'),
                  child: _buildResultCard(context, _result!),
                ),
              if (_historicalResult != null)
                Container(
                  key: const Key('kellyHistoricalResultCard'),
                  child:
                      _buildHistoricalResultCard(context, _historicalResult!),
                ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildHistoricalResultCard(
      BuildContext context, KellyHistoricalResult historical) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'Derived from historical data',
          child: Column(
            children: [
              MetricRow(
                label: 'Expected Return',
                subLabel: 'Per-period',
                value:
                    '${(historical.expectedReturn * 100).toStringAsFixed(3)}%',
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Variance',
                subLabel: 'Per-period',
                value: historical.variance.toStringAsFixed(6),
              ),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.md),
        _buildResultCard(context, historical.result),
      ],
    );
  }

  Widget _buildResultCard(BuildContext context, KellyResult result) {
    return SectionCard(
      title: 'KELLY RESULT',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          MetricRow(
              label: 'Full Kelly',
              value: '${(result.kellyFraction * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
            label: 'Half Kelly',
            subLabel: 'Recommended',
            value: '${(result.halfKellyFraction * 100).toStringAsFixed(2)}%',
            valueColor: AppColors.positive,
          ),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Expected Growth Rate',
              value: result.expectedGrowthRate.toStringAsFixed(4)),
          const SizedBox(height: AppSpacing.md),
          const Text(
            'Half Kelly is commonly recommended in practice to reduce the risk of extreme '
            'drawdowns, at a modest cost to growth rate.',
            style: AppTypography.metricSubLabel,
          ),
        ],
      ),
    );
  }
}

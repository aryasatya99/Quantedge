import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/risk_analytics_repository.dart';
import '../../domain/var_result.dart';
import '../providers/risk_analytics_provider.dart';
import 'risk_error_banner.dart';

enum _DataSource { demo, real }

/// Value at Risk tab -- data flow UNCHANGED from before the redesign:
/// `riskAnalyticsRepository.calculateVar` (manual returns) or
/// `calculateVarFromHistoricalData` (POST /risk/var/historical, real
/// return series resolved by the backend) -- only visuals/copy changed.
class VarTab extends ConsumerStatefulWidget {
  const VarTab({super.key});

  @override
  ConsumerState<VarTab> createState() => _VarTabState();
}

class _VarTabState extends ConsumerState<VarTab> {
  final _returnsController = TextEditingController(
    text:
        '0.01,-0.02,0.015,-0.01,0.02,-0.03,0.005,-0.015,0.01,-0.025,0.03,-0.005,0.02,-0.01,0.015',
  );
  final _confidenceController = TextEditingController(text: '0.95');
  final _symbolController = TextEditingController(text: 'AAPL');
  bool _isLoading = false;
  VarResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _returnsController.dispose();
    _confidenceController.dispose();
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _calculate() async {
    final confidence = double.tryParse(_confidenceController.text);
    if (confidence == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content: Text('Check the confidence level you entered.')),
      );
      return;
    }

    if (_dataSource == _DataSource.real) {
      final symbol = _symbolController.text.trim();
      if (symbol.isEmpty || _startDate == null || _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Fill in symbol and date range first.')),
        );
        return;
      }
      if (!_startDate!.isBefore(_endDate!)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Start date must be before end date.')),
        );
        return;
      }
    }

    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final repository = ref.read(riskAnalyticsRepositoryProvider);

      final result = _dataSource == _DataSource.real
          ? await repository.calculateVarFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              confidenceLevel: confidence,
            )
          : await repository.calculateVar(
              returns: _returnsController.text
                  .split(',')
                  .map((s) => double.parse(s.trim()))
                  .toList(),
              confidenceLevel: confidence,
            );
      setState(() => _result = result);
    } on RiskDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Failed to calculate: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 560),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Estimate potential portfolio loss over a given horizon, using either a '
              'manual return series or real historical data resolved by the backend.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('varDataSourceSelector'),
                    segments: const [
                      ButtonSegment(
                          value: _DataSource.demo,
                          label: Text('Demo (manual)')),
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
                  const SizedBox(height: AppSpacing.md),
                  if (_dataSource == _DataSource.demo) ...[
                    const Text(
                      'Enter historical returns, comma-separated, e.g. 0.01,-0.02,0.015',
                      style: AppTypography.metricSubLabel,
                    ),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      controller: _returnsController,
                      decoration: const InputDecoration(
                          labelText: 'Historical Returns'),
                      maxLines: 3,
                    ),
                  ] else ...[
                    const Text(
                      'Real returns are resolved by the backend for the symbol and date '
                      'range below.',
                      style: AppTypography.metricSubLabel,
                    ),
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
                  TextField(
                    controller: _confidenceController,
                    decoration: const InputDecoration(
                        labelText: 'Confidence Level (e.g. 0.95)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                  const SizedBox(height: AppSpacing.lg),
                  FilledButton(
                    key: const Key('varCalculateButton'),
                    onPressed: _isLoading ? null : _calculate,
                    child: _isLoading
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Calculate VaR'),
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              RiskErrorBanner(
                  key: const Key('varErrorMessage'), message: _error!),
            ],
            if (_result != null) ...[
              const SizedBox(height: AppSpacing.lg),
              SectionCard(
                key: const Key('varResultCard'),
                title: 'RESULTS',
                child: Column(
                  children: [
                    MetricRow(
                      label: 'Historical VaR',
                      value:
                          '${(_result!.historicalVar * 100).toStringAsFixed(2)}%',
                      valueColor: AppColors.negative,
                    ),
                    const Divider(color: AppColors.border, height: 24),
                    MetricRow(
                      label: 'Parametric VaR',
                      value:
                          '${(_result!.parametricVar * 100).toStringAsFixed(2)}%',
                      valueColor: AppColors.negative,
                    ),
                    const Divider(color: AppColors.border, height: 24),
                    MetricRow(
                      label: 'Conditional VaR (CVaR)',
                      value:
                          '${(_result!.conditionalVar * 100).toStringAsFixed(2)}%',
                      valueColor: AppColors.negative,
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

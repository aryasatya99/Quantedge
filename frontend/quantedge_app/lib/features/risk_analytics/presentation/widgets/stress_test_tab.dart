import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/risk_analytics_repository.dart';
import '../../domain/stress_test_result.dart';
import '../providers/risk_analytics_provider.dart';
import 'risk_error_banner.dart';

enum _DataSource { demo, real }

/// Stress Testing tab -- data flow UNCHANGED from before the redesign:
/// `riskAnalyticsRepository.runStressTest` (manual portfolio value) or
/// `runStressTestFromHistoricalData` (POST /risk/stress-test/historical,
/// portfolio value derived by the backend from real historical closing
/// price × shares) -- only visuals/copy changed. Scenario shock
/// percentages are the SAME real historical scenarios (2008 crash,
/// COVID crash, dot-com bust, etc.) already returned by the backend.
class StressTestTab extends ConsumerStatefulWidget {
  const StressTestTab({super.key});

  @override
  ConsumerState<StressTestTab> createState() => _StressTestTabState();
}

class _StressTestTabState extends ConsumerState<StressTestTab> {
  final _portfolioValueController = TextEditingController(text: '100000');
  final _symbolController = TextEditingController(text: 'AAPL');
  final _sharesController = TextEditingController(text: '100');
  bool _isLoading = false;
  List<StressTestResult>? _results;
  // Real mode only -- shows the real price basis (last_close) &
  // portfolio_value derived by the backend -- NEVER recomputed here.
  double? _lastClose;
  double? _resolvedPortfolioValue;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _portfolioValueController.dispose();
    _symbolController.dispose();
    _sharesController.dispose();
    super.dispose();
  }

  Future<void> _runStressTest() async {
    if (_dataSource == _DataSource.real) {
      final symbol = _symbolController.text.trim();
      final shares = double.tryParse(_sharesController.text);
      if (symbol.isEmpty ||
          shares == null ||
          shares <= 0 ||
          _startDate == null ||
          _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text(
                  'Fill in symbol, number of shares, and date range first.')),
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
      _lastClose = null;
      _resolvedPortfolioValue = null;
    });
    try {
      final repository = ref.read(riskAnalyticsRepositoryProvider);

      if (_dataSource == _DataSource.real) {
        final historical = await repository.runStressTestFromHistoricalData(
          symbol: _symbolController.text.trim(),
          startDate: _startDate!,
          endDate: _endDate!,
          shares: double.parse(_sharesController.text),
        );
        setState(() {
          _results = historical.results;
          _lastClose = historical.lastClose;
          _resolvedPortfolioValue = historical.portfolioValue;
        });
      } else {
        final results = await repository.runStressTest(
          double.parse(_portfolioValueController.text),
        );
        setState(() => _results = results);
      }
    } on RiskDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Failed to run stress test: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  String _formatScenarioName(String raw) {
    return raw
        .split('_')
        .map((word) => word[0].toUpperCase() + word.substring(1))
        .join(' ');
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
              'Impact of historical crisis scenarios (2008 / COVID / dot-com / flash '
              'crash — historical shock percentages, not a forecast) on the portfolio. '
              'This is a scenario SIMULATION, not data that actually happened to your '
              'portfolio.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('stressTestDataSourceSelector'),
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
                    const Text('Portfolio value entered manually.',
                        style: AppTypography.metricSubLabel),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      key: const Key('stressTestPortfolioValueField'),
                      controller: _portfolioValueController,
                      decoration:
                          const InputDecoration(labelText: 'Portfolio Value'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                  ] else ...[
                    const Text(
                      'Portfolio value is derived by the backend from the most recent real '
                      'closing price (shares × last close) for the symbol and date range below.',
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
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      key: const Key('stressTestSharesField'),
                      controller: _sharesController,
                      enabled: !_isLoading,
                      decoration:
                          const InputDecoration(labelText: 'Number of Shares'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.lg),
                  FilledButton(
                    key: const Key('stressTestRunButton'),
                    onPressed: _isLoading ? null : _runStressTest,
                    child: _isLoading
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Run Stress Test'),
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              RiskErrorBanner(
                  key: const Key('stressTestErrorMessage'), message: _error!),
            ],
            if (_resolvedPortfolioValue != null && _lastClose != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Padding(
                key: const Key('stressTestResolvedPortfolioValue'),
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
                child: Text(
                  'Last close: \$${_lastClose!.toStringAsFixed(2)} → Portfolio value: '
                  '\$${_resolvedPortfolioValue!.toStringAsFixed(2)}',
                  style: AppTypography.metricSubLabel,
                ),
              ),
            ],
            if (_results != null) ...[
              const SizedBox(height: AppSpacing.lg),
              SectionCard(
                title: 'SCENARIO RESULTS',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    for (var i = 0; i < _results!.length; i++) ...[
                      if (i > 0)
                        const Divider(color: AppColors.border, height: 24),
                      _ScenarioRow(
                        result: _results![i],
                        label: _formatScenarioName(_results![i].scenario),
                      ),
                    ],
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

class _ScenarioRow extends StatelessWidget {
  final StressTestResult result;
  final String label;

  const _ScenarioRow({required this.result, required this.label});

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label,
                  style: AppTypography.metricValue.copyWith(fontSize: 13)),
              const SizedBox(height: 2),
              Text(
                'Shock: ${(result.priceShockPercent * 100).toStringAsFixed(0)}%',
                style: AppTypography.metricSubLabel,
              ),
            ],
          ),
        ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text(
              '-\$${result.absoluteLoss.toStringAsFixed(0)}',
              style: const TextStyle(
                color: AppColors.negative,
                fontWeight: FontWeight.w700,
                fontFamily: 'monospace',
                fontSize: 13,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              '${(result.percentLoss * 100).toStringAsFixed(1)}%',
              style: const TextStyle(
                color: AppColors.textSecondary,
                fontFamily: 'monospace',
                fontSize: 12,
              ),
            ),
          ],
        ),
      ],
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/risk_analytics_repository.dart';
import '../../domain/monte_carlo_result.dart';
import '../providers/risk_analytics_provider.dart';
import 'risk_error_banner.dart';

enum _DataSource { demo, real }

/// Monte Carlo tab -- data flow UNCHANGED from before the redesign:
/// `riskAnalyticsRepository.runMonteCarlo` (manual GBM parameters) or
/// `runMonteCarloFromHistoricalData` (POST /risk/monte-carlo/historical,
/// GBM parameters derived by the backend from real historical prices) --
/// only visuals/copy changed.
class MonteCarloTab extends ConsumerStatefulWidget {
  const MonteCarloTab({super.key});

  @override
  ConsumerState<MonteCarloTab> createState() => _MonteCarloTabState();
}

class _MonteCarloTabState extends ConsumerState<MonteCarloTab> {
  final _priceController = TextEditingController(text: '100');
  final _returnController = TextEditingController(text: '0.08');
  final _volatilityController = TextEditingController(text: '0.2');
  final _horizonController = TextEditingController(text: '1');
  final _symbolController = TextEditingController(text: 'AAPL');
  bool _isLoading = false;
  MonteCarloResult? _result;
  MonteCarloHistoricalResult? _historicalResult;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _priceController.dispose();
    _returnController.dispose();
    _volatilityController.dispose();
    _horizonController.dispose();
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _simulate() async {
    final horizon = double.tryParse(_horizonController.text);
    if (horizon == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Check the horizon you entered.')),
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
      _result = null;
      _historicalResult = null;
    });
    try {
      final repository = ref.read(riskAnalyticsRepositoryProvider);

      if (_dataSource == _DataSource.real) {
        final result = await repository.runMonteCarloFromHistoricalData(
          symbol: _symbolController.text.trim(),
          startDate: _startDate!,
          endDate: _endDate!,
          timeHorizonYears: horizon,
        );
        setState(() => _historicalResult = result);
      } else {
        final result = await repository.runMonteCarlo(
          initialPrice: double.parse(_priceController.text),
          expectedReturn: double.parse(_returnController.text),
          volatility: double.parse(_volatilityController.text),
          timeHorizonYears: horizon,
        );
        setState(() => _result = result);
      }
    } on RiskDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Simulation failed: $e');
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
              'Monte Carlo simulation (Geometric Brownian Motion, 10,000 scenarios) — '
              'projects a range of future portfolio values from either manual GBM '
              'parameters or real historical data.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'CONFIGURATION',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_DataSource>(
                    key: const Key('monteCarloDataSourceSelector'),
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
                      'GBM parameters (initial price/expected return/volatility) entered manually.',
                      style: AppTypography.metricSubLabel,
                    ),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      controller: _priceController,
                      decoration:
                          const InputDecoration(labelText: 'Initial Price'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      controller: _returnController,
                      decoration: const InputDecoration(
                          labelText: 'Annual Expected Return (e.g. 0.08)'),
                      keyboardType: const TextInputType.numberWithOptions(
                          decimal: true, signed: true),
                    ),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      controller: _volatilityController,
                      decoration: const InputDecoration(
                          labelText: 'Annual Volatility (e.g. 0.2)'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                  ] else ...[
                    const Text(
                      'GBM parameters (initial price/expected return/volatility) are DERIVED '
                      'by the backend from real historical prices for the symbol and date '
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
                    controller: _horizonController,
                    decoration:
                        const InputDecoration(labelText: 'Horizon (years)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                  const SizedBox(height: AppSpacing.lg),
                  FilledButton(
                    key: const Key('monteCarloRunButton'),
                    onPressed: _isLoading ? null : _simulate,
                    child: _isLoading
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Run Simulation'),
                  ),
                ],
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              RiskErrorBanner(
                  key: const Key('monteCarloErrorMessage'), message: _error!),
            ],
            if (_result != null) ...[
              const SizedBox(height: AppSpacing.lg),
              _MonteCarloResultView(
                  key: const Key('monteCarloResultCard'), result: _result!),
            ],
            if (_historicalResult != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Container(
                key: const Key('monteCarloHistoricalResultCard'),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SectionCard(
                      title: 'GBM PARAMETERS (from historical data)',
                      child: Column(
                        children: [
                          _paramRow('Initial Price',
                              '\$${_historicalResult!.initialPrice.toStringAsFixed(2)}'),
                          _paramRow(
                            'Expected Return (annualized)',
                            '${(_historicalResult!.expectedReturn * 100).toStringAsFixed(2)}%',
                          ),
                          _paramRow(
                            'Volatility (annualized)',
                            '${(_historicalResult!.volatility * 100).toStringAsFixed(2)}%',
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: AppSpacing.lg),
                    _MonteCarloResultView(result: _historicalResult!.result),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _paramRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: AppTypography.cardLabel),
          Text(value, style: AppTypography.metricValue),
        ],
      ),
    );
  }
}

class _MonteCarloResultView extends StatelessWidget {
  final MonteCarloResult result;

  const _MonteCarloResultView({super.key, required this.result});

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'SIMULATED PRICE DISTRIBUTION',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _MonteCarloRangeBar(
            key: const Key('monteCarloRangeBar'),
            p5: result.percentile5,
            median: result.medianFinalPrice,
            p95: result.percentile95,
          ),
          const SizedBox(height: AppSpacing.lg),
          KpiGrid(
            maxColumns: 3,
            cards: [
              KpiCard(
                label: 'Mean Final Price',
                value: '\$${result.meanFinalPrice.toStringAsFixed(2)}',
                accentColor: AppColors.accentBlue,
              ),
              KpiCard(
                label: 'Median Final Price',
                value: '\$${result.medianFinalPrice.toStringAsFixed(2)}',
                accentColor: AppColors.accentBlue,
              ),
              KpiCard(
                label: 'Probability of Loss',
                value:
                    '${(result.probabilityOfLoss * 100).toStringAsFixed(2)}%',
                accentColor: AppColors.negative,
              ),
              KpiCard(
                label: '5th Percentile',
                value: '\$${result.percentile5.toStringAsFixed(2)}',
                accentColor: AppColors.negative,
              ),
              KpiCard(
                label: '95th Percentile',
                value: '\$${result.percentile95.toStringAsFixed(2)}',
                accentColor: AppColors.positive,
              ),
              KpiCard(
                label: 'VaR 95% (simulated)',
                value: '${(result.var95 * 100).toStringAsFixed(2)}%',
                accentColor: AppColors.negative,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Visual range bar for the simulated price distribution -- p5/median/
/// p95 are ALL real values returned by the backend
/// (`MonteCarloResult`), never fabricated. This is deliberately a
/// single-horizon spread visualization, NOT a multi-year fan chart:
/// QuantEdge's `/risk/monte-carlo` endpoint returns only one horizon's
/// summary statistics, not a time-evolving simulation path, so a
/// SWFTLT-style year-by-year percentile band would require inventing
/// intermediate data points that don't exist.
class _MonteCarloRangeBar extends StatelessWidget {
  final double p5;
  final double median;
  final double p95;

  const _MonteCarloRangeBar({
    super.key,
    required this.p5,
    required this.median,
    required this.p95,
  });

  @override
  Widget build(BuildContext context) {
    final range = p95 - p5;
    final medianFraction =
        range <= 0 ? 0.5 : ((median - p5) / range).clamp(0.0, 1.0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Text('SIMULATED RANGE (P5 – P95)',
            style: AppTypography.sectionLabel),
        const SizedBox(height: AppSpacing.sm),
        LayoutBuilder(
          builder: (context, constraints) {
            return SizedBox(
              height: 24,
              child: Stack(
                children: [
                  Container(
                    decoration: BoxDecoration(
                      color: AppColors.accentBlue.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(4),
                      border: Border.all(color: AppColors.border),
                    ),
                  ),
                  Positioned(
                    left: (constraints.maxWidth * medianFraction - 1)
                        .clamp(0.0, constraints.maxWidth - 2),
                    top: 0,
                    bottom: 0,
                    child: Container(width: 2, color: AppColors.accentBlue),
                  ),
                ],
              ),
            );
          },
        ),
        const SizedBox(height: AppSpacing.xs),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('P5: \$${p5.toStringAsFixed(2)}',
                style: AppTypography.metricSubLabel),
            Text('Median: \$${median.toStringAsFixed(2)}',
                style: AppTypography.metricSubLabel
                    .copyWith(color: AppColors.accentBlue)),
            Text('P95: \$${p95.toStringAsFixed(2)}',
                style: AppTypography.metricSubLabel),
          ],
        ),
      ],
    );
  }
}

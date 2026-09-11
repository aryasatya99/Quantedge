import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../../core/widgets/trade_table.dart';
import '../../../backtesting/presentation/providers/backtesting_provider.dart';
import '../../../backtesting/presentation/widgets/equity_curve_chart.dart';
import '../../domain/research_result.dart';
import '../providers/research_provider.dart';
import '../providers/research_state.dart';

enum _DataSource { demo, real }

/// Research & Analytics -- restyled to match the established dark
/// "fintech" design system (SWFTLT visual reference), using the shared
/// `SectionCard`/`MetricRow` (replacing the feature-local
/// `ResearchSectionCard`/`ResearchMetricRow`, which were only used
/// here) instead of a bespoke card system. Aggregates backtest + risk
/// (+ factor/ML when supplied) from the EXISTING POST /research/analyze
/// (see GenerateResearchAnalysisUseCase) into one coherent research
/// result. NO quantitative calculation happens in Flutter -- every
/// number and every "insight" string on this screen is exactly what
/// the backend returned (`result.insights`, parsed directly from JSON,
/// never generated client-side).
///
/// Factor/ML sections have no UI picker for factor_returns/ml_features
/// (large historical arrays) in this app -- deliberately marked "not
/// requested" on each card instead of being fabricated or silently
/// hidden (see ResearchSectionNotRequested below).
class ResearchPage extends ConsumerStatefulWidget {
  const ResearchPage({super.key});

  @override
  ConsumerState<ResearchPage> createState() => _ResearchPageState();
}

class _ResearchPageState extends ConsumerState<ResearchPage> {
  final _shortWindowController = TextEditingController(text: '20');
  final _longWindowController = TextEditingController(text: '50');
  final _capitalController = TextEditingController(text: '10000');
  final _symbolController = TextEditingController(text: 'AAPL');
  final _benchmarkSymbolController = TextEditingController();
  bool _includeTrades = false;
  bool _includeRisk = true;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _shortWindowController.dispose();
    _longWindowController.dispose();
    _capitalController.dispose();
    _symbolController.dispose();
    _benchmarkSymbolController.dispose();
    super.dispose();
  }

  void _runAnalysis() {
    final shortWindow = int.tryParse(_shortWindowController.text);
    final longWindow = int.tryParse(_longWindowController.text);
    final capital = double.tryParse(_capitalController.text);
    if (shortWindow == null || longWindow == null || capital == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Check the parameters you entered.')),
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

      final benchmarkSymbol = _benchmarkSymbolController.text.trim();
      ref.read(researchNotifierProvider.notifier).runAnalysisFromHistoricalData(
            symbol: symbol,
            startDate: _startDate!,
            endDate: _endDate!,
            shortWindow: shortWindow,
            longWindow: longWindow,
            initialCapital: capital,
            includeTrades: _includeTrades,
            includeRisk: _includeRisk,
            benchmarkSymbol: benchmarkSymbol.isEmpty ? null : benchmarkSymbol,
          );
      return;
    }

    // Synthetic (random walk) price data -- reuses the SAME generator
    // BacktestingPage already uses (not a second implementation), for
    // consistency. Demo mode only -- Real mode uses the existing
    // Historical Market Data infra via POST /research/analyze/historical.
    final repository = ref.read(backtestingRepositoryProvider);
    final prices = repository.generateSyntheticPrices(numDays: 250);

    ref.read(researchNotifierProvider.notifier).runAnalysis(
          prices: prices,
          shortWindow: shortWindow,
          longWindow: longWindow,
          initialCapital: capital,
          includeTrades: _includeTrades,
          includeRisk: _includeRisk,
        );
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(researchNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 900),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildConfigForm(state),
              const SizedBox(height: AppSpacing.xl),
              _buildBody(context, state),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildConfigForm(ResearchState state) {
    final isLoading = state is ResearchLoading;
    return SectionCard(
      title: 'RESEARCH CONFIGURATION',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text('Strategy', style: AppTypography.cardLabel),
          const SizedBox(height: AppSpacing.xs),
          const Text(
            'Moving Average Crossover',
            style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 13,
                fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: AppSpacing.lg),
          SegmentedButton<_DataSource>(
            key: const Key('researchDataSourceSelector'),
            segments: const [
              ButtonSegment(
                  value: _DataSource.demo, label: Text('Demo (synthetic)')),
              ButtonSegment(
                  value: _DataSource.real, label: Text('Real (historical)')),
            ],
            selected: {_dataSource},
            onSelectionChanged: isLoading
                ? null
                : (selection) => setState(() => _dataSource = selection.first),
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            _dataSource == _DataSource.demo
                ? 'Synthetic price data (random walk) is generated for this demo -- the backend '
                    'computes every metric shown below.'
                : 'Real historical prices are resolved by the backend for the symbol and date '
                    'range below -- the backend computes every metric shown below.',
            style: AppTypography.metricSubLabel,
          ),
          if (_dataSource == _DataSource.real) ...[
            const SizedBox(height: AppSpacing.md),
            HistoricalDataSelector(
              symbolController: _symbolController,
              startDate: _startDate,
              endDate: _endDate,
              enabled: !isLoading,
              onStartDateChanged: (d) => setState(() => _startDate = d),
              onEndDateChanged: (d) => setState(() => _endDate = d),
            ),
            const SizedBox(height: AppSpacing.md),
            TextField(
              key: const Key('researchBenchmarkSymbolField'),
              controller: _benchmarkSymbolController,
              enabled: !isLoading,
              textCapitalization: TextCapitalization.characters,
              decoration: const InputDecoration(
                labelText: 'Benchmark Symbol (optional)',
                hintText: 'e.g. SPY -- leave empty to skip benchmark CAPM',
              ),
            ),
          ],
          const SizedBox(height: AppSpacing.md),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const Key('researchShortWindowField'),
                  controller: _shortWindowController,
                  decoration:
                      const InputDecoration(labelText: 'Short MA Window'),
                  keyboardType: TextInputType.number,
                ),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: TextField(
                  key: const Key('researchLongWindowField'),
                  controller: _longWindowController,
                  decoration:
                      const InputDecoration(labelText: 'Long MA Window'),
                  keyboardType: TextInputType.number,
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          TextField(
            key: const Key('researchCapitalField'),
            controller: _capitalController,
            decoration: const InputDecoration(labelText: 'Initial Capital'),
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
          ),
          Material(
            type: MaterialType.transparency,
            child: Column(
              children: [
                CheckboxListTile(
                  key: const Key('researchIncludeRiskCheckbox'),
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Include risk analysis (VaR)'),
                  value: _includeRisk,
                  onChanged: (v) => setState(() => _includeRisk = v ?? true),
                ),
                CheckboxListTile(
                  key: const Key('researchIncludeTradesCheckbox'),
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Include trade-level statistics'),
                  value: _includeTrades,
                  onChanged: (v) => setState(() => _includeTrades = v ?? false),
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          FilledButton(
            key: const Key('researchRunButton'),
            onPressed: isLoading ? null : _runAnalysis,
            child: isLoading
                ? const SizedBox(
                    height: 20,
                    width: 20,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Run Research Analysis'),
          ),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context, ResearchState state) {
    return switch (state) {
      ResearchInitial() => const SizedBox.shrink(),
      ResearchLoading() => const Padding(
          padding: EdgeInsets.symmetric(vertical: AppSpacing.xxl),
          child: Center(child: CircularProgressIndicator()),
        ),
      ResearchSuccess(:final result) => _buildResult(result),
      ResearchError(:final message) => Padding(
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.xl),
          child: Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to run research analysis.',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(
                  message,
                  key: const Key('researchErrorMessage'),
                  style: AppTypography.metricSubLabel,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.lg),
                FilledButton(
                    onPressed: _runAnalysis, child: const Text('Retry')),
              ],
            ),
          ),
        ),
    };
  }

  Widget _buildResult(ResearchAnalysisResult result) {
    return Column(
      key: const Key('researchResultColumn'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (result.insights.isNotEmpty) ...[
          _buildInsightsCard(result.insights),
          const SizedBox(height: AppSpacing.lg),
        ],
        _buildPerformanceCard(result.backtest),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'EQUITY CURVE',
          child: SizedBox(
              height: 220,
              child:
                  EquityCurveChart(equityCurve: result.backtest.equityCurve)),
        ),
        if (result.backtest.trades != null) ...[
          const SizedBox(height: AppSpacing.lg),
          SectionCard(
            title: 'TRADES',
            child: TradeTable(
                trades: result.backtest.trades!,
                stats: result.backtest.tradeStats),
          ),
        ],
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'RISK',
          child: result.risk != null
              ? _buildRiskSection(result.risk!)
              : const ResearchSectionNotRequested(
                  reason: 'Risk analysis was not requested for this run.',
                ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'BENCHMARK',
          child: result.benchmark != null
              ? _buildBenchmarkSection(result.benchmark!)
              : ResearchSectionNotRequested(
                  reason: result.benchmarkUnavailableReason ??
                      'Benchmark CAPM was not requested for this run (Demo mode, or no '
                          'benchmark symbol/returns supplied).',
                ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'FACTOR EXPOSURE',
          child: result.factor != null
              ? _buildFactorSection(result.factor!)
              : const ResearchSectionNotRequested(
                  reason:
                      'Factor regression requires caller-supplied factor return series, which '
                      'this screen does not yet collect -- not requested for this run.',
                ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'ML STRATEGY COMPARISON',
          child: result.mlComparison != null
              ? _buildMlSection(result.mlComparison!)
              : const ResearchSectionNotRequested(
                  reason:
                      'ML walk-forward comparison requires a caller-supplied feature matrix, '
                      'which this screen does not yet collect -- not requested for this run.',
                ),
        ),
      ],
    );
  }

  Widget _buildInsightsCard(List<String> insights) {
    return Container(
      key: const Key('researchInsightsCard'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      decoration: BoxDecoration(
        color: AppColors.accentBlue.withValues(alpha: 0.08),
        border: Border.all(color: AppColors.accentBlue.withValues(alpha: 0.3)),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('RESEARCH INSIGHTS', style: AppTypography.sectionLabel),
          const SizedBox(height: AppSpacing.md),
          for (final insight in insights)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('•  ',
                      style: TextStyle(
                          color: AppColors.textPrimary, fontSize: 13)),
                  Expanded(
                    child: Text(
                      insight,
                      style: const TextStyle(
                          color: AppColors.textPrimary, fontSize: 13),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildPerformanceCard(ResearchBacktestSection backtest) {
    return SectionCard(
      title: 'PERFORMANCE',
      child: Column(
        children: [
          MetricRow(
            label: 'Total Return',
            value: '${(backtest.totalReturn * 100).toStringAsFixed(2)}%',
            valueColor: AppColors.deltaColor(backtest.totalReturn),
          ),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Annualized Return',
              value:
                  '${(backtest.annualizedReturn * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Volatility (annualized)',
              value:
                  '${(backtest.annualizedVolatility * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Sharpe Ratio',
              value: backtest.sharpeRatio.toStringAsFixed(3)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Sortino Ratio',
              value: backtest.sortinoRatio.toStringAsFixed(3)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Calmar Ratio',
              value: backtest.calmarRatio.toStringAsFixed(3)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
            label: 'Max Drawdown',
            value: '${(backtest.maxDrawdown * 100).toStringAsFixed(2)}%',
            valueColor: AppColors.negative,
          ),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Drawdown Duration',
              value: '${backtest.maxDrawdownDuration} periods'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
            label: 'Recovery Duration',
            value: backtest.recoveryDuration != null
                ? '${backtest.recoveryDuration} periods'
                : null,
            subLabel: backtest.recoveryDuration == null
                ? 'Not recovered by end of data'
                : null,
          ),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Recovery Factor',
              value: backtest.recoveryFactor.toStringAsFixed(3)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(label: 'Trades', value: '${backtest.numTrades}'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Win Rate (period)',
              value: '${(backtest.winRate * 100).toStringAsFixed(2)}%'),
        ],
      ),
    );
  }

  Widget _buildRiskSection(ResearchRiskSection risk) {
    return Column(
      children: [
        MetricRow(
            label: 'Historical VaR',
            value: '${(risk.historicalVar * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Parametric VaR',
            value: '${(risk.parametricVar * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Conditional VaR',
            value: '${(risk.conditionalVar * 100).toStringAsFixed(2)}%'),
      ],
    );
  }

  Widget _buildBenchmarkSection(ResearchBenchmarkSection benchmark) {
    return Column(
      children: [
        MetricRow(label: 'Beta', value: benchmark.beta.toStringAsFixed(4)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Expected Return (CAPM)',
            value: '${(benchmark.expectedReturn * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Alpha',
            value: '${(benchmark.alpha * 100).toStringAsFixed(4)}%'),
      ],
    );
  }

  Widget _buildFactorSection(ResearchFactorSection factor) {
    final entries = factor.factorLoadings.entries.toList();
    return Column(
      children: [
        MetricRow(label: 'Alpha', value: factor.alpha.toStringAsFixed(5)),
        for (final entry in entries) ...[
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: '${entry.key} Beta',
              value: entry.value.toStringAsFixed(3)),
        ],
        const Divider(color: AppColors.border, height: 24),
        MetricRow(label: 'R²', value: factor.rSquared.toStringAsFixed(3)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Adjusted R²',
            value: factor.adjustedRSquared.toStringAsFixed(3)),
      ],
    );
  }

  Widget _buildMlSection(ResearchMlComparisonSection ml) {
    return Column(
      children: [
        MetricRow(
            label: 'ML Total Return',
            value: '${(ml.mlTotalReturn * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Baseline (Buy & Hold) Return',
            value: '${(ml.baselineTotalReturn * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'Return Difference',
          value: '${(ml.returnDifference * 100).toStringAsFixed(2)}%',
          valueColor: AppColors.deltaColor(ml.returnDifference),
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Sharpe Difference',
            value: ml.sharpeDifference.toStringAsFixed(3)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Drawdown Difference',
            value: '${(ml.drawdownDifference * 100).toStringAsFixed(2)}%'),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Trades (ML vs Baseline)',
            value: '${ml.mlNumTrades} vs ${ml.baselineNumTrades}'),
        if (ml.mlRSquared != null) ...[
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Prediction R²', value: ml.mlRSquared!.toStringAsFixed(3)),
        ],
        if (ml.mlRmse != null) ...[
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Prediction RMSE', value: ml.mlRmse!.toStringAsFixed(5)),
        ],
        if (ml.mlMae != null) ...[
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Prediction MAE', value: ml.mlMae!.toStringAsFixed(5)),
        ],
      ],
    );
  }
}

/// Explicit placeholder for an optional section that was NOT requested
/// -- different from "unavailable because the backend failed"; here the
/// section was deliberately not requested (factor/ML sections need
/// extra input this screen has no picker for yet).
class ResearchSectionNotRequested extends StatelessWidget {
  final String reason;

  const ResearchSectionNotRequested({super.key, required this.reason});

  @override
  Widget build(BuildContext context) {
    return Text(
      reason,
      style: AppTypography.metricSubLabel.copyWith(fontStyle: FontStyle.italic),
    );
  }
}

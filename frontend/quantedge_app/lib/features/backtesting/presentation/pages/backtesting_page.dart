import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/error_banner.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/backtesting_repository.dart';
import '../../domain/backtest_result.dart';
import '../providers/backtesting_provider.dart';
import '../widgets/backtest_trade_log_table.dart';
import '../widgets/equity_curve_chart.dart';

enum _DataSource { demo, real }

/// Backtesting -- restyled to match the Dashboard/Portfolio/Watchlist/
/// Risk Analytics redesign's dark "fintech" design system (SWFTLT
/// visual reference), while the data flow is UNCHANGED:
/// `backtestingRepository.runBacktest` (synthetic prices, demo mode)
/// or `runBacktestFromHistoricalData` (real historical prices, real
/// mode) -- same provider, same strategy (Moving Average Crossover),
/// same transaction-cost parameters. The ONLY functional addition is
/// passing `includeTrades: true` in real mode, which surfaces the
/// backend's EXISTING trade log capability (`trades`/`trade_stats`,
/// already modeled by the shared `Trade`/`TradeStats` classes used by
/// Research/ML Walk-Forward/ML Comparison) -- demo mode has no
/// `includeTrades` parameter on `runBacktest()`, so its Trade Log
/// section always shows an explicit "unavailable in Demo mode" state,
/// never fabricated rows.
class BacktestingPage extends ConsumerStatefulWidget {
  const BacktestingPage({super.key});

  @override
  ConsumerState<BacktestingPage> createState() => _BacktestingPageState();
}

class _BacktestingPageState extends ConsumerState<BacktestingPage> {
  final _shortWindowController = TextEditingController(text: '20');
  final _longWindowController = TextEditingController(text: '50');
  final _capitalController = TextEditingController(text: '10000');
  final _symbolController = TextEditingController(text: 'AAPL');
  final _commissionController = TextEditingController(text: '0');
  final _slippageController = TextEditingController(text: '0');
  final _spreadController = TextEditingController(text: '0');
  final _fixedFeeController = TextEditingController(text: '0');

  bool _isLoading = false;
  bool _transactionCostsEnabled = false;
  BacktestResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _shortWindowController.dispose();
    _longWindowController.dispose();
    _capitalController.dispose();
    _symbolController.dispose();
    _commissionController.dispose();
    _slippageController.dispose();
    _spreadController.dispose();
    _fixedFeeController.dispose();
    super.dispose();
  }

  double _parseCostField(TextEditingController controller) {
    return double.tryParse(controller.text) ?? 0.0;
  }

  Future<void> _runBacktest() async {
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
      final repository = ref.read(backtestingRepositoryProvider);

      final commissionPct = _transactionCostsEnabled
          ? _parseCostField(_commissionController)
          : 0.0;
      final slippagePct =
          _transactionCostsEnabled ? _parseCostField(_slippageController) : 0.0;
      final spreadCostPct =
          _transactionCostsEnabled ? _parseCostField(_spreadController) : 0.0;
      final fixedFee =
          _transactionCostsEnabled ? _parseCostField(_fixedFeeController) : 0.0;

      final result = _dataSource == _DataSource.real
          ? await repository.runBacktestFromHistoricalData(
              symbol: _symbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              shortWindow: int.parse(_shortWindowController.text),
              longWindow: int.parse(_longWindowController.text),
              initialCapital: double.parse(_capitalController.text),
              transactionCostPct: commissionPct,
              slippagePct: slippagePct,
              spreadCostPct: spreadCostPct,
              fixedFee: fixedFee,
              includeTrades: true,
            )
          : await repository.runBacktest(
              prices: repository.generateSyntheticPrices(numDays: 250),
              shortWindow: int.parse(_shortWindowController.text),
              longWindow: int.parse(_longWindowController.text),
              initialCapital: double.parse(_capitalController.text),
              transactionCostPct: commissionPct,
              slippagePct: slippagePct,
              spreadCostPct: spreadCostPct,
              fixedFee: fixedFee,
            );

      setState(() => _result = result);
    } on BacktestDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Failed to run backtest: $e');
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
        child: LayoutBuilder(
          builder: (context, constraints) {
            final isWide = constraints.maxWidth >= 900;
            final config = _ConfigPanel(
              shortWindowController: _shortWindowController,
              longWindowController: _longWindowController,
              capitalController: _capitalController,
              symbolController: _symbolController,
              commissionController: _commissionController,
              slippageController: _slippageController,
              spreadController: _spreadController,
              fixedFeeController: _fixedFeeController,
              isLoading: _isLoading,
              transactionCostsEnabled: _transactionCostsEnabled,
              onTransactionCostsChanged: (v) =>
                  setState(() => _transactionCostsEnabled = v),
              dataSource: _dataSource,
              onDataSourceChanged: (v) => setState(() => _dataSource = v),
              startDate: _startDate,
              endDate: _endDate,
              onStartDateChanged: (d) => setState(() => _startDate = d),
              onEndDateChanged: (d) => setState(() => _endDate = d),
              onRun: _runBacktest,
            );
            final results = _ResultsPanel(
              isLoading: _isLoading,
              result: _result,
              error: _error,
              isRealMode: _dataSource == _DataSource.real,
            );

            if (isWide) {
              // Plain Row (no IntrinsicHeight/stretch): the config panel is
              // much shorter than the results column, and stretching it to
              // match would leave a large empty gap inside its card.
              return Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SizedBox(width: 300, child: config),
                  const SizedBox(width: AppSpacing.lg),
                  Expanded(child: results),
                ],
              );
            }
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                config,
                const SizedBox(height: AppSpacing.lg),
                results
              ],
            );
          },
        ),
      ),
    );
  }
}

class _ConfigPanel extends StatelessWidget {
  final TextEditingController shortWindowController;
  final TextEditingController longWindowController;
  final TextEditingController capitalController;
  final TextEditingController symbolController;
  final TextEditingController commissionController;
  final TextEditingController slippageController;
  final TextEditingController spreadController;
  final TextEditingController fixedFeeController;
  final bool isLoading;
  final bool transactionCostsEnabled;
  final ValueChanged<bool> onTransactionCostsChanged;
  final _DataSource dataSource;
  final ValueChanged<_DataSource> onDataSourceChanged;
  final DateTime? startDate;
  final DateTime? endDate;
  final ValueChanged<DateTime> onStartDateChanged;
  final ValueChanged<DateTime> onEndDateChanged;
  final VoidCallback onRun;

  const _ConfigPanel({
    required this.shortWindowController,
    required this.longWindowController,
    required this.capitalController,
    required this.symbolController,
    required this.commissionController,
    required this.slippageController,
    required this.spreadController,
    required this.fixedFeeController,
    required this.isLoading,
    required this.transactionCostsEnabled,
    required this.onTransactionCostsChanged,
    required this.dataSource,
    required this.onDataSourceChanged,
    required this.startDate,
    required this.endDate,
    required this.onStartDateChanged,
    required this.onEndDateChanged,
    required this.onRun,
  });

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'BACKTEST CONFIGURATION',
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
            key: const Key('backtestDataSourceSelector'),
            segments: const [
              ButtonSegment(
                  value: _DataSource.demo, label: Text('Demo (synthetic)')),
              ButtonSegment(
                  value: _DataSource.real, label: Text('Real (historical)')),
            ],
            selected: {dataSource},
            onSelectionChanged:
                isLoading ? null : (s) => onDataSourceChanged(s.first),
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            dataSource == _DataSource.demo
                ? 'Prices generated synthetically (random walk) for demo — NOT real market data.'
                : 'Real historical prices resolved by the backend for the symbol and date range below.',
            style: AppTypography.metricSubLabel,
          ),
          if (dataSource == _DataSource.real) ...[
            const SizedBox(height: AppSpacing.md),
            HistoricalDataSelector(
              symbolController: symbolController,
              startDate: startDate,
              endDate: endDate,
              enabled: !isLoading,
              onStartDateChanged: onStartDateChanged,
              onEndDateChanged: onEndDateChanged,
            ),
          ],
          const SizedBox(height: AppSpacing.lg),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: shortWindowController,
                  decoration:
                      const InputDecoration(labelText: 'Short MA Window'),
                  keyboardType: TextInputType.number,
                ),
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: TextField(
                  controller: longWindowController,
                  decoration:
                      const InputDecoration(labelText: 'Long MA Window'),
                  keyboardType: TextInputType.number,
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          TextField(
            controller: capitalController,
            decoration: const InputDecoration(labelText: 'Initial Capital'),
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
          ),
          const SizedBox(height: AppSpacing.lg),
          // SwitchListTile paints ink/background on the nearest Material
          // ancestor -- without this wrapper, sitting inside SectionCard's
          // colored Container triggers "ink splashes may be invisible".
          Material(
            type: MaterialType.transparency,
            child: SwitchListTile(
              key: const Key('transactionCostsToggle'),
              contentPadding: EdgeInsets.zero,
              title: const Text('Transaction Costs',
                  style: TextStyle(fontSize: 13)),
              subtitle: Text(
                transactionCostsEnabled
                    ? 'Commission, slippage, spread, and fixed fee will be applied to returns.'
                    : 'Disabled — backtest runs without transaction costs (default).',
                style: AppTypography.metricSubLabel,
              ),
              value: transactionCostsEnabled,
              onChanged: isLoading ? null : onTransactionCostsChanged,
            ),
          ),
          if (transactionCostsEnabled) ...[
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    key: const Key('commissionField'),
                    controller: commissionController,
                    decoration:
                        const InputDecoration(labelText: 'Commission (%)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: TextField(
                    key: const Key('slippageField'),
                    controller: slippageController,
                    decoration:
                        const InputDecoration(labelText: 'Slippage (%)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    key: const Key('spreadField'),
                    controller: spreadController,
                    decoration:
                        const InputDecoration(labelText: 'Spread Cost (%)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: TextField(
                    key: const Key('fixedFeeField'),
                    controller: fixedFeeController,
                    decoration:
                        const InputDecoration(labelText: 'Fixed Fee (\$)'),
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                  ),
                ),
              ],
            ),
          ],
          const SizedBox(height: AppSpacing.lg),
          FilledButton(
            key: const Key('backtestRunButton'),
            onPressed: isLoading ? null : onRun,
            child: isLoading
                ? const SizedBox(
                    height: 20,
                    width: 20,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Run Backtest'),
          ),
        ],
      ),
    );
  }
}

class _ResultsPanel extends StatelessWidget {
  final bool isLoading;
  final BacktestResult? result;
  final String? error;
  final bool isRealMode;

  const _ResultsPanel({
    required this.isLoading,
    required this.result,
    required this.error,
    required this.isRealMode,
  });

  @override
  Widget build(BuildContext context) {
    if (error != null) {
      return ErrorBanner(
          key: const Key('backtestErrorMessage'), message: error!);
    }

    if (isLoading) {
      return const SectionCard(
        title: 'RUNNING BACKTEST',
        child: Center(
          child: Padding(
            padding: EdgeInsets.symmetric(vertical: AppSpacing.xxl),
            child: CircularProgressIndicator(),
          ),
        ),
      );
    }

    if (result == null) {
      return const SectionCard(
        title: 'RESULTS',
        child: Padding(
          padding: EdgeInsets.symmetric(vertical: AppSpacing.xl),
          child: Column(
            children: [
              Icon(Icons.show_chart, size: 32, color: AppColors.textMuted),
              SizedBox(height: AppSpacing.sm),
              Text(
                'Configure and run a backtest',
                style: TextStyle(
                    color: AppColors.textSecondary,
                    fontSize: 13,
                    fontWeight: FontWeight.w600),
              ),
              SizedBox(height: 4),
              Text(
                'Choose a data source, window sizes, and capital, then click Run Backtest.',
                style: AppTypography.metricSubLabel,
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      );
    }

    final r = result!;
    return Column(
      key: const Key('backtestResultColumn'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        KpiGrid(
          maxColumns: 4,
          cards: [
            KpiCard(
              label: 'Net Return',
              value: '${(r.totalReturn * 100).toStringAsFixed(2)}%',
              accentColor: AppColors.deltaColor(r.totalReturn),
            ),
            KpiCard(
              label: 'Annualized Return',
              value: '${(r.annualizedReturn * 100).toStringAsFixed(2)}%',
              accentColor: AppColors.deltaColor(r.annualizedReturn),
            ),
            KpiCard(
              label: 'Sharpe Ratio',
              value: r.sharpeRatio.toStringAsFixed(3),
              accentColor: AppColors.accentBlue,
            ),
            KpiCard(
              label: 'Max Drawdown',
              value: '-${(r.maxDrawdown * 100).toStringAsFixed(2)}%',
              accentColor: AppColors.negative,
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.lg),
        _ResultTabs(result: r, isRealMode: isRealMode),
      ],
    );
  }
}

/// Overview / Trade Log / Chart -- SWFTLT's Backtesting result tabs,
/// folding SWFTLT's separate "Risk Metrics" tab into "Overview" since
/// SWFTLT's own Overview tab already shows Performance + Risk panels
/// side by side (Sortino/Calmar/Drawdown Duration/Recovery Factor
/// included there) -- a dedicated Risk Metrics tab would just repeat a
/// subset of the same fields already visible in Overview. Uses the
/// SAME `DefaultTabController`/`TabBar`/`TabBarView` styling pattern
/// already established in Risk Analytics (reused, not a new generic
/// abstraction) -- kept as a length-3 controller here so tab switching
/// is plain built-in Flutter tab state, no custom build-order logic.
class _ResultTabs extends StatelessWidget {
  final BacktestResult result;
  final bool isRealMode;

  const _ResultTabs({required this.result, required this.isRealMode});

  @override
  Widget build(BuildContext context) {
    final r = result;

    return DefaultTabController(
      length: 3,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: AppColors.border)),
            ),
            child: const TabBar(
              isScrollable: true,
              tabAlignment: TabAlignment.start,
              indicatorColor: AppColors.accentBlue,
              indicatorWeight: 2,
              labelColor: AppColors.textPrimary,
              unselectedLabelColor: AppColors.textSecondary,
              labelStyle: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
              unselectedLabelStyle:
                  TextStyle(fontSize: 12, fontWeight: FontWeight.w400),
              dividerColor: Colors.transparent,
              tabs: [
                Tab(text: 'Overview'),
                Tab(text: 'Trade Log'),
                Tab(text: 'Chart'),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),
          // Fixed height so TabBarView (needs a bounded main-axis extent)
          // can lay out inside the page's own SingleChildScrollView --
          // tall enough for the taller of the 3 tabs (Overview) with its
          // own internal scroll for smaller viewports.
          SizedBox(
            height: 620,
            child: TabBarView(
              children: [
                SingleChildScrollView(child: _OverviewTab(result: r)),
                SingleChildScrollView(
                  child: SectionCard(
                    title: 'TRADE LOG',
                    child: r.trades != null && r.trades!.isNotEmpty
                        ? BacktestTradeLogTable(trades: r.trades!)
                        : Text(
                            isRealMode
                                ? 'No trades were generated for this backtest.'
                                : 'Trade log is only available in Real (historical) mode.',
                            style: AppTypography.metricSubLabel,
                          ),
                  ),
                ),
                SingleChildScrollView(
                  child: SectionCard(
                    title: 'EQUITY CURVE',
                    child: SizedBox(
                      height: 400,
                      child: EquityCurveChart(equityCurve: r.equityCurve),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _OverviewTab extends StatelessWidget {
  final BacktestResult result;

  const _OverviewTab({required this.result});

  @override
  Widget build(BuildContext context) {
    final r = result;

    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 640;
        final performance = SectionCard(
          title: 'PERFORMANCE',
          child: Column(
            children: [
              MetricRow(
                  label: 'Net Return',
                  value: '${(r.totalReturn * 100).toStringAsFixed(2)}%'),
              if (r.totalTransactionCost > 0) ...[
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                    label: 'Gross Return',
                    value: '${(r.grossReturn * 100).toStringAsFixed(2)}%'),
                const Divider(color: AppColors.border, height: 24),
                MetricRow(
                  label: 'Total Transaction Cost',
                  value: '\$${r.totalTransactionCost.toStringAsFixed(2)}',
                  valueColor: AppColors.negative,
                ),
              ],
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Annualized Volatility',
                value: '${(r.annualizedVolatility * 100).toStringAsFixed(2)}%',
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'Total Trades', value: '${r.numTrades}'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Win Rate',
                  value: '${(r.winRate * 100).toStringAsFixed(2)}%'),
            ],
          ),
        );
        final risk = SectionCard(
          title: 'RISK METRICS',
          child: Column(
            children: [
              MetricRow(
                  label: 'Sharpe Ratio',
                  value: r.sharpeRatio.toStringAsFixed(3)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Sortino Ratio',
                  value: r.sortinoRatio.toStringAsFixed(3)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Calmar Ratio',
                  value: r.calmarRatio.toStringAsFixed(3)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Max Drawdown',
                value: '${(r.maxDrawdown * 100).toStringAsFixed(2)}%',
                valueColor: AppColors.negative,
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Drawdown Duration',
                  value: '${r.maxDrawdownDuration} periods'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Recovery Duration',
                value: r.recoveryDuration != null
                    ? '${r.recoveryDuration} periods'
                    : null,
                subLabel: r.recoveryDuration == null
                    ? 'Not recovered by end of data'
                    : null,
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Recovery Factor',
                  value: r.recoveryFactor.toStringAsFixed(3)),
            ],
          ),
        );

        if (isWide) {
          return IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(child: performance),
                const SizedBox(width: AppSpacing.lg),
                Expanded(child: risk),
              ],
            ),
          );
        }
        return Column(
          children: [performance, const SizedBox(height: AppSpacing.lg), risk],
        );
      },
    );
  }
}

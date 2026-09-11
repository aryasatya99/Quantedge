import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../backtesting/domain/backtest_result.dart';
import '../../../backtesting/presentation/providers/backtesting_provider.dart';
import '../../../backtesting/presentation/widgets/equity_curve_chart.dart';
import '../../domain/historical_backtest_result.dart';
import '../../domain/strategy_definition.dart';
import '../providers/strategy_provider.dart';
import '../widgets/condition_group_editor.dart';
import '../widgets/position_sizing_editor.dart';
import '../widgets/strategy_preview.dart';

/// Halaman untuk membuat/mengedit StrategyDefinition secara visual.
/// Jika [existingStrategy] diberikan, halaman ini dalam mode edit.
class StrategyBuilderPage extends ConsumerStatefulWidget {
  final StrategyDefinition? existingStrategy;

  /// Jika diberikan (dan [existingStrategy] null), form di-pre-fill dari
  /// strategy ini TAPI Save akan membuat strategy BARU (mode duplicate).
  final StrategyDefinition? duplicateFrom;

  const StrategyBuilderPage(
      {super.key, this.existingStrategy, this.duplicateFrom});

  @override
  ConsumerState<StrategyBuilderPage> createState() =>
      _StrategyBuilderPageState();
}

class _StrategyBuilderPageState extends ConsumerState<StrategyBuilderPage> {
  late final TextEditingController _nameController;
  late final TextEditingController _descriptionController;
  late final TextEditingController _symbolController;

  late ConditionGroup _entryRule;
  late ConditionGroup _exitRule;
  late PositionSizing _positionSizing;

  bool _isSaving = false;
  bool _isBacktesting = false;
  String? _errorMessage;
  String? _savedStrategyId;
  BacktestResult? _backtestResult;

  late final TextEditingController _historicalSymbolController;
  DateTime? _historicalStartDate;
  DateTime? _historicalEndDate;
  bool _isHistoricalBacktesting = false;
  String? _historicalErrorMessage;
  HistoricalBacktestResult? _historicalBacktestResult;

  /// null = tidak ada filter symbol (dipakai sebagai family key
  /// mlModelsProvider) -- lihat _onSymbolChangedForMlModels.
  String? _mlModelsSymbol;

  @override
  void initState() {
    super.initState();
    final existing = widget.existingStrategy ?? widget.duplicateFrom;
    final isDuplicate =
        widget.existingStrategy == null && widget.duplicateFrom != null;
    _nameController = TextEditingController(
      text: isDuplicate
          ? '${existing?.name ?? ''} (Copy)'
          : (existing?.name ?? ''),
    );
    _descriptionController =
        TextEditingController(text: existing?.description ?? '');
    _symbolController = TextEditingController(text: existing?.symbol ?? '');
    _mlModelsSymbol = existing?.symbol?.trim().isEmpty ?? true
        ? null
        : existing!.symbol!.trim();
    _symbolController.addListener(_onSymbolChangedForMlModels);
    _entryRule = existing?.entryRule ??
        ConditionGroup(
          operator: LogicalOperator.and,
          conditions: [
            Condition(
              left: Operand.indicatorOperand(IndicatorType.sma, 20),
              operator: ComparisonOperator.greaterThan,
              right: Operand.indicatorOperand(IndicatorType.sma, 50),
            ),
          ],
        );
    _exitRule = existing?.exitRule ??
        ConditionGroup(
          operator: LogicalOperator.and,
          conditions: [
            Condition(
              left: Operand.indicatorOperand(IndicatorType.sma, 20),
              operator: ComparisonOperator.lessThan,
              right: Operand.indicatorOperand(IndicatorType.sma, 50),
            ),
          ],
        );
    _positionSizing = existing?.positionSizing ??
        const PositionSizing(
            type: PositionSizingType.percentOfCapital, value: 10);
    _savedStrategyId = widget.existingStrategy?.id;
    _historicalSymbolController =
        TextEditingController(text: existing?.symbol ?? '');
  }

  @override
  void dispose() {
    _nameController.dispose();
    _descriptionController.dispose();
    _symbolController.removeListener(_onSymbolChangedForMlModels);
    _symbolController.dispose();
    _historicalSymbolController.dispose();
    super.dispose();
  }

  /// Symbol strategi (kalau diisi) dipakai untuk memfilter GET /ml/models
  /// -- lihat mlModelsProvider. null berarti tanpa filter (semua model).
  void _onSymbolChangedForMlModels() {
    final trimmed = _symbolController.text.trim();
    final newSymbol = trimmed.isEmpty ? null : trimmed;
    if (newSymbol != _mlModelsSymbol) {
      setState(() => _mlModelsSymbol = newSymbol);
    }
  }

  Future<void> _saveStrategy() async {
    setState(() {
      _isSaving = true;
      _errorMessage = null;
    });

    try {
      final repository = ref.read(strategyRepositoryProvider);
      final symbol = _symbolController.text.trim().isEmpty
          ? null
          : _symbolController.text.trim();

      final saved = _savedStrategyId == null
          ? await repository.createStrategy(
              name: _nameController.text,
              description: _descriptionController.text,
              symbol: symbol,
              timeframe: null,
              entryRule: _entryRule,
              exitRule: _exitRule,
              positionSizing: _positionSizing,
            )
          : await repository.updateStrategy(
              id: _savedStrategyId!,
              name: _nameController.text,
              description: _descriptionController.text,
              symbol: symbol,
              timeframe: null,
              entryRule: _entryRule,
              exitRule: _exitRule,
              positionSizing: _positionSizing,
            );

      setState(() => _savedStrategyId = saved.id);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Strategy saved')),
        );
      }
    } catch (e) {
      setState(() => _errorMessage = 'Failed to save strategy: $e');
    } finally {
      setState(() => _isSaving = false);
    }
  }

  Future<void> _runBacktest() async {
    setState(() {
      _isBacktesting = true;
      _errorMessage = null;
      _backtestResult = null;
    });

    try {
      if (_savedStrategyId == null) {
        await _saveStrategy();
      }
      if (_savedStrategyId == null) {
        throw Exception('Strategy must be saved before running a backtest');
      }

      final backtestingRepository = ref.read(backtestingRepositoryProvider);
      final prices =
          backtestingRepository.generateSyntheticPrices(numDays: 250);

      final result =
          await ref.read(strategyRepositoryProvider).backtestStrategy(
                id: _savedStrategyId!,
                prices: prices,
                initialCapital: 10000.0,
                transactionCostPct: 0.001,
              );

      setState(() => _backtestResult = result);
    } catch (e) {
      setState(() => _errorMessage = 'Failed to run backtest: $e');
    } finally {
      setState(() => _isBacktesting = false);
    }
  }

  Future<void> _pickHistoricalStartDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _historicalStartDate ??
          DateTime.now().subtract(const Duration(days: 365)),
      firstDate: DateTime(2000),
      lastDate: DateTime.now(),
    );
    if (picked != null) {
      setState(() => _historicalStartDate = picked);
    }
  }

  Future<void> _pickHistoricalEndDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _historicalEndDate ?? DateTime.now(),
      firstDate: DateTime(2000),
      lastDate: DateTime.now(),
    );
    if (picked != null) {
      setState(() => _historicalEndDate = picked);
    }
  }

  Future<void> _runHistoricalBacktest() async {
    setState(() {
      _isHistoricalBacktesting = true;
      _historicalErrorMessage = null;
      _historicalBacktestResult = null;
    });

    try {
      if (_savedStrategyId == null) {
        await _saveStrategy();
      }
      if (_savedStrategyId == null) {
        throw Exception('Strategy must be saved before running a backtest');
      }
      if (_historicalSymbolController.text.trim().isEmpty) {
        throw Exception('Symbol is required');
      }
      if (_historicalStartDate == null || _historicalEndDate == null) {
        throw Exception('Start date and end date are required');
      }

      final result = await ref
          .read(strategyRepositoryProvider)
          .backtestStrategyFromHistoricalData(
            id: _savedStrategyId!,
            symbol: _historicalSymbolController.text.trim(),
            startDate: _historicalStartDate!,
            endDate: _historicalEndDate!,
          );

      setState(() => _historicalBacktestResult = result);
    } catch (e) {
      setState(() =>
          _historicalErrorMessage = 'Failed to run historical backtest: $e');
    } finally {
      setState(() => _isHistoricalBacktesting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final mlModelsAsync = ref.watch(mlModelsProvider(_mlModelsSymbol));
    void retryLoadMlModels() =>
        ref.invalidate(mlModelsProvider(_mlModelsSymbol));

    // This page is pushed via Navigator.push (MaterialPageRoute), NOT
    // one of AppShell's 15 shell-wrapped routes -- unlike the redesigned
    // shell pages, it keeps its own Scaffold/AppBar (no shell topbar to
    // rely on for chrome/back navigation). AppBar/background colors
    // pick up the same dark tokens via the app's global ThemeData
    // (AppTheme.darkTheme) automatically; the condition-builder form
    // itself is left as-is (business logic + a large ML-operand test
    // suite depend on its exact structure).
    return Scaffold(
      appBar: AppBar(
        title: Text(
            widget.existingStrategy != null ? 'Edit Strategy' : 'New Strategy'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 800),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Strategy Information',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 12),
              TextField(
                key: const Key('strategyNameField'),
                controller: _nameController,
                decoration: const InputDecoration(labelText: 'Strategy Name'),
                maxLength: 100,
              ),
              TextField(
                key: const Key('strategyDescriptionField'),
                controller: _descriptionController,
                decoration: const InputDecoration(labelText: 'Description'),
                maxLength: 1000,
                maxLines: 2,
              ),
              TextField(
                key: const Key('strategySymbolField'),
                controller: _symbolController,
                decoration:
                    const InputDecoration(labelText: 'Symbol (optional)'),
              ),
              const SizedBox(height: 24),
              Text('Entry Conditions',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              ConditionGroupEditor(
                groupKey: 'entry',
                group: _entryRule,
                onChanged: (g) => setState(() => _entryRule = g),
                mlModelsAsync: mlModelsAsync,
                onRetryLoadMlModels: retryLoadMlModels,
              ),
              const SizedBox(height: 24),
              Text('Exit Conditions',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              ConditionGroupEditor(
                groupKey: 'exit',
                group: _exitRule,
                onChanged: (g) => setState(() => _exitRule = g),
                mlModelsAsync: mlModelsAsync,
                onRetryLoadMlModels: retryLoadMlModels,
              ),
              const SizedBox(height: 24),
              Text('Position Sizing',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              PositionSizingEditor(
                positionSizing: _positionSizing,
                onChanged: (p) => setState(() => _positionSizing = p),
              ),
              const SizedBox(height: 24),
              StrategyPreview(
                entryRule: _entryRule,
                exitRule: _exitRule,
                positionSizing: _positionSizing,
              ),
              const SizedBox(height: 24),
              if (_errorMessage != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(
                    _errorMessage!,
                    key: const Key('strategyBuilderErrorText'),
                    style:
                        TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                ),
              Row(
                children: [
                  Expanded(
                    child: FilledButton(
                      key: const Key('saveStrategyButton'),
                      onPressed: _isSaving ? null : _saveStrategy,
                      child: _isSaving
                          ? const SizedBox(
                              height: 20,
                              width: 20,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Text('Save Strategy'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: OutlinedButton(
                      key: const Key('runBacktestButton'),
                      onPressed: _isBacktesting ? null : _runBacktest,
                      child: _isBacktesting
                          ? const SizedBox(
                              height: 20,
                              width: 20,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Text('Run Backtest'),
                    ),
                  ),
                ],
              ),
              if (_backtestResult != null) ...[
                const SizedBox(height: 24),
                _buildBacktestResult(context, _backtestResult!),
              ],
              const SizedBox(height: 32),
              const Divider(),
              const SizedBox(height: 8),
              Text('Historical Backtest',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 4),
              Text(
                'Run this strategy against real historical price data for a symbol and date range.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              const SizedBox(height: 12),
              TextField(
                key: const Key('historicalSymbolField'),
                controller: _historicalSymbolController,
                decoration: const InputDecoration(labelText: 'Symbol'),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      key: const Key('historicalStartDateButton'),
                      onPressed: _pickHistoricalStartDate,
                      child: Text(
                        _historicalStartDate == null
                            ? 'Start Date'
                            : _historicalStartDate!
                                .toIso8601String()
                                .split('T')
                                .first,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: OutlinedButton(
                      key: const Key('historicalEndDateButton'),
                      onPressed: _pickHistoricalEndDate,
                      child: Text(
                        _historicalEndDate == null
                            ? 'End Date'
                            : _historicalEndDate!
                                .toIso8601String()
                                .split('T')
                                .first,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              if (_historicalErrorMessage != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(
                    _historicalErrorMessage!,
                    key: const Key('historicalBacktestErrorText'),
                    style:
                        TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                ),
              FilledButton(
                key: const Key('runHistoricalBacktestButton'),
                onPressed:
                    _isHistoricalBacktesting ? null : _runHistoricalBacktest,
                child: _isHistoricalBacktesting
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Run Historical Backtest'),
              ),
              if (_historicalBacktestResult != null) ...[
                const SizedBox(height: 24),
                _buildHistoricalBacktestResult(
                    context, _historicalBacktestResult!),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBacktestResult(BuildContext context, BacktestResult result) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          color: Theme.of(context).colorScheme.primaryContainer,
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _metricRow('Total Return',
                    '${(result.totalReturn * 100).toStringAsFixed(2)}%'),
                _metricRow(
                  'Annualized Return',
                  '${(result.annualizedReturn * 100).toStringAsFixed(2)}%',
                ),
                _metricRow(
                    'Sharpe Ratio', result.sharpeRatio.toStringAsFixed(3)),
                _metricRow(
                    'Sortino Ratio', result.sortinoRatio.toStringAsFixed(3)),
                _metricRow(
                    'Calmar Ratio', result.calmarRatio.toStringAsFixed(3)),
                _metricRow('Max Drawdown',
                    '${(result.maxDrawdown * 100).toStringAsFixed(2)}%'),
                _metricRow('Number of Trades', result.numTrades.toString()),
                _metricRow('Win Rate',
                    '${(result.winRate * 100).toStringAsFixed(2)}%'),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Text('Equity Curve', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        SizedBox(
            height: 250,
            child: EquityCurveChart(equityCurve: result.equityCurve)),
      ],
    );
  }

  Widget _buildHistoricalBacktestResult(
      BuildContext context, HistoricalBacktestResult result) {
    if (result.status == BacktestAvailability.unavailable ||
        result.result == null) {
      return Card(
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  Icon(Icons.info_outline,
                      color: Theme.of(context).colorScheme.onSurfaceVariant),
                  const SizedBox(width: 8),
                  Text(
                    'Backtest unavailable',
                    key: const Key('historicalBacktestUnavailableText'),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                result.reason ??
                    'Historical data is not available for this request.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Backtest completed with results',
          key: const Key('historicalBacktestCompletedText'),
          style: Theme.of(context).textTheme.titleMedium,
        ),
        const SizedBox(height: 12),
        _buildBacktestResult(context, result.result!),
      ],
    );
  }

  Widget _metricRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label),
          Text(value, style: const TextStyle(fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}

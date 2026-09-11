import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/multi_symbol_historical_data_selector.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/rebalancing_result.dart';
import '../providers/portfolio_theory_provider.dart';

enum _RebalanceMode { periodic, threshold }

enum _Frequency { monthly, quarterly, yearly }

/// POST /portfolio-theory/rebalance/historical (Milestone 20) --
/// mensimulasikan rebalancing PERIODIC (monthly/quarterly/yearly) atau
/// THRESHOLD (deviasi bobot > threshold) untuk portfolio N-symbol.
/// TIDAK ADA mode demo -- rebalancing periodik butuh tanggal kalender
/// riil (SAMA prinsip HistoricalDataSelector di tab lain, kecuali di
/// sini historical data BUKAN opsional).
class RebalancingTab extends ConsumerStatefulWidget {
  const RebalancingTab({super.key});

  @override
  ConsumerState<RebalancingTab> createState() => _RebalancingTabState();
}

class _RebalancingTabState extends ConsumerState<RebalancingTab> {
  bool _isLoading = false;
  RebalancingResult? _result;
  String? _error;

  final List<TextEditingController> _symbolControllers = [
    TextEditingController(text: 'AAPL'),
    TextEditingController(text: 'MSFT'),
    TextEditingController(text: 'NVDA'),
  ];
  final _targetWeightsController = TextEditingController(text: '0.4,0.3,0.3');
  DateTime? _startDate;
  DateTime? _endDate;

  _RebalanceMode _mode = _RebalanceMode.periodic;
  _Frequency _frequency = _Frequency.monthly;
  final _thresholdController = TextEditingController(text: '0.05');

  bool _transactionCostsEnabled = false;
  final _commissionController = TextEditingController(text: '0');
  final _slippageController = TextEditingController(text: '0');
  final _spreadController = TextEditingController(text: '0');
  final _fixedFeeController = TextEditingController(text: '0');

  @override
  void dispose() {
    for (final c in _symbolControllers) {
      c.dispose();
    }
    _targetWeightsController.dispose();
    _thresholdController.dispose();
    _commissionController.dispose();
    _slippageController.dispose();
    _spreadController.dispose();
    _fixedFeeController.dispose();
    super.dispose();
  }

  void _addSymbol() =>
      setState(() => _symbolControllers.add(TextEditingController()));

  void _removeSymbol(int index) {
    setState(() {
      _symbolControllers[index].dispose();
      _symbolControllers.removeAt(index);
    });
  }

  List<double>? _parseCommaSeparated(String text) {
    try {
      return text.split(',').map((s) => double.parse(s.trim())).toList();
    } catch (_) {
      return null;
    }
  }

  double _parseCostField(TextEditingController controller) {
    return double.tryParse(controller.text) ?? 0.0;
  }

  Future<void> _run() async {
    final symbols = _symbolControllers.map((c) => c.text.trim()).toList();
    if (symbols.any((s) => s.isEmpty) ||
        _startDate == null ||
        _endDate == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content:
                Text('Isi semua symbol dan rentang tanggal terlebih dahulu.')),
      );
      return;
    }
    if (!_startDate!.isBefore(_endDate!)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Start date harus sebelum end date.')),
      );
      return;
    }

    final targetWeights = _parseCommaSeparated(_targetWeightsController.text);
    if (targetWeights == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content: Text('Target weights harus berupa angka dipisah koma.')),
      );
      return;
    }

    double? threshold;
    if (_mode == _RebalanceMode.threshold) {
      threshold = double.tryParse(_thresholdController.text);
      if (threshold == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Threshold harus berupa angka.')),
        );
        return;
      }
    }

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final repository = ref.read(portfolioTheoryRepositoryProvider);
      final result = await repository.runPortfolioRebalancingFromHistoricalData(
        symbols: symbols,
        startDate: _startDate!,
        endDate: _endDate!,
        targetWeights: targetWeights,
        mode: _mode == _RebalanceMode.periodic ? 'PERIODIC' : 'THRESHOLD',
        frequency: _mode == _RebalanceMode.periodic
            ? _frequency.name.toUpperCase()
            : null,
        threshold: threshold,
        transactionCostPct: _transactionCostsEnabled
            ? _parseCostField(_commissionController)
            : 0.0,
        slippagePct: _transactionCostsEnabled
            ? _parseCostField(_slippageController)
            : 0.0,
        spreadCostPct:
            _transactionCostsEnabled ? _parseCostField(_spreadController) : 0.0,
        fixedFee: _transactionCostsEnabled
            ? _parseCostField(_fixedFeeController)
            : 0.0,
      );
      setState(() => _result = result);
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menjalankan rebalancing: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 700),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Simulasikan bagaimana portfolio berevolusi kalau bobotnya dijaga dekat target '
                'lewat rebalancing periodik atau threshold-based. Butuh data historis riil '
                '(rebalancing periodik memerlukan tanggal kalender).',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 16),
              MultiSymbolHistoricalDataSelector(
                symbolControllers: _symbolControllers,
                startDate: _startDate,
                endDate: _endDate,
                enabled: !_isLoading,
                onStartDateChanged: (d) => setState(() => _startDate = d),
                onEndDateChanged: (d) => setState(() => _endDate = d),
                onAddSymbol: _addSymbol,
                onRemoveSymbol: _removeSymbol,
              ),
              const SizedBox(height: 12),
              TextField(
                key: const Key('rebalancingTargetWeightsField'),
                controller: _targetWeightsController,
                decoration: const InputDecoration(
                  labelText:
                      'Target Weights (dipisah koma, satu per aset, Σ=1)',
                ),
              ),
              const SizedBox(height: 16),
              SegmentedButton<_RebalanceMode>(
                key: const Key('rebalancingModeSelector'),
                segments: const [
                  ButtonSegment(
                      value: _RebalanceMode.periodic, label: Text('Periodic')),
                  ButtonSegment(
                      value: _RebalanceMode.threshold,
                      label: Text('Threshold')),
                ],
                selected: {_mode},
                onSelectionChanged: _isLoading
                    ? null
                    : (selection) => setState(() => _mode = selection.first),
              ),
              const SizedBox(height: 12),
              if (_mode == _RebalanceMode.periodic)
                SegmentedButton<_Frequency>(
                  key: const Key('rebalancingFrequencySelector'),
                  segments: const [
                    ButtonSegment(
                        value: _Frequency.monthly, label: Text('Monthly')),
                    ButtonSegment(
                        value: _Frequency.quarterly, label: Text('Quarterly')),
                    ButtonSegment(
                        value: _Frequency.yearly, label: Text('Yearly')),
                  ],
                  selected: {_frequency},
                  onSelectionChanged: _isLoading
                      ? null
                      : (selection) =>
                          setState(() => _frequency = selection.first),
                )
              else
                TextField(
                  key: const Key('rebalancingThresholdField'),
                  controller: _thresholdController,
                  decoration: const InputDecoration(
                      labelText: 'Threshold (%, e.g. 0.05 = 5%)'),
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                ),
              const SizedBox(height: 20),
              Material(
                type: MaterialType.transparency,
                child: SwitchListTile(
                  key: const Key('rebalancingTransactionCostsToggle'),
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Transaction Costs'),
                  subtitle: Text(
                    _transactionCostsEnabled
                        ? 'Commission, slippage, spread, dan fixed fee akan diterapkan ke turnover.'
                        : 'Dinonaktifkan -- simulasi berjalan tanpa biaya transaksi (default).',
                    style: AppTypography.metricSubLabel,
                  ),
                  value: _transactionCostsEnabled,
                  onChanged: _isLoading
                      ? null
                      : (value) =>
                          setState(() => _transactionCostsEnabled = value),
                ),
              ),
              if (_transactionCostsEnabled) ...[
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('rebalancingCommissionField'),
                        controller: _commissionController,
                        decoration: const InputDecoration(
                            labelText: 'Commission (%, e.g. 0.001)'),
                        keyboardType: const TextInputType.numberWithOptions(
                            decimal: true),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextField(
                        key: const Key('rebalancingSlippageField'),
                        controller: _slippageController,
                        decoration: const InputDecoration(
                            labelText: 'Slippage (%, e.g. 0.001)'),
                        keyboardType: const TextInputType.numberWithOptions(
                            decimal: true),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('rebalancingSpreadField'),
                        controller: _spreadController,
                        decoration: const InputDecoration(
                            labelText: 'Spread Cost (%, e.g. 0.001)'),
                        keyboardType: const TextInputType.numberWithOptions(
                            decimal: true),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextField(
                        key: const Key('rebalancingFixedFeeField'),
                        controller: _fixedFeeController,
                        decoration: const InputDecoration(
                            labelText: 'Fixed Fee (\$ per rebalance)'),
                        keyboardType: const TextInputType.numberWithOptions(
                            decimal: true),
                      ),
                    ),
                  ],
                ),
              ],
              const SizedBox(height: 20),
              FilledButton(
                key: const Key('rebalancingRunButton'),
                onPressed: _isLoading ? null : _run,
                child: _isLoading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Run Rebalancing Simulation'),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Text(
                  _error!,
                  key: const Key('rebalancingError'),
                  style: const TextStyle(color: AppColors.negative),
                ),
              if (_result != null) _buildResult(context, _result!),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, RebalancingResult result) {
    return Column(
      key: const Key('rebalancingResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'REBALANCING RESULT',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              MetricRow(
                  label: 'Net Return',
                  value: '${(result.totalReturn * 100).toStringAsFixed(2)}%'),
              const Divider(color: AppColors.border, height: 24),
              if (result.totalTransactionCost > 0) ...[
                MetricRow(
                    label: 'Gross Return',
                    value: '${(result.grossReturn * 100).toStringAsFixed(2)}%'),
                const Divider(color: AppColors.border, height: 24),
              ],
              MetricRow(
                  label: 'CAGR',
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
                  label: 'Sortino Ratio',
                  value: result.sortinoRatio.toStringAsFixed(3)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Max Drawdown',
                  value: '${(result.maxDrawdown * 100).toStringAsFixed(2)}%'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Number of Rebalances',
                  value: result.numRebalances.toString()),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Total Turnover',
                  value: '${(result.totalTurnover * 100).toStringAsFixed(2)}%'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: 'Total Transaction Cost',
                value: '\$${result.totalTransactionCost.toStringAsFixed(2)}',
              ),
            ],
          ),
        ),
        if (result.events.isNotEmpty) ...[
          const SizedBox(height: 16),
          SectionCard(
            title: 'REBALANCE EVENTS',
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: DataTable(
                key: const Key('rebalancingEventsTable'),
                headingRowHeight: 36,
                dataRowMinHeight: 36,
                dataRowMaxHeight: 40,
                headingTextStyle: AppTypography.cardLabel,
                columns: const [
                  DataColumn(label: Text('Date')),
                  DataColumn(label: Text('Reason')),
                  DataColumn(label: Text('Turnover')),
                  DataColumn(label: Text('Cost')),
                ],
                rows: result.events
                    .map(
                      (e) => DataRow(
                        cells: [
                          DataCell(Text(
                            '${e.date.year}-${e.date.month.toString().padLeft(2, '0')}-'
                            '${e.date.day.toString().padLeft(2, '0')}',
                            style: const TextStyle(
                                fontFamily: 'monospace',
                                color: AppColors.textSecondary,
                                fontSize: 12),
                          )),
                          DataCell(
                              Text(e.reason, style: AppTypography.cardLabel)),
                          DataCell(Text(
                            '${(e.turnover * 100).toStringAsFixed(2)}%',
                            style: const TextStyle(
                                fontFamily: 'monospace',
                                color: AppColors.textSecondary,
                                fontSize: 12),
                          )),
                          DataCell(Text(
                            '\$${e.cost.toStringAsFixed(2)}',
                            style: const TextStyle(
                                fontFamily: 'monospace',
                                color: AppColors.negative,
                                fontSize: 12),
                          )),
                        ],
                      ),
                    )
                    .toList(),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

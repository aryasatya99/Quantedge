import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/multi_symbol_historical_data_selector.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/portfolio_metrics_result.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

/// POST /portfolio-theory/metrics (demo) / POST
/// /portfolio-theory/metrics/historical (real) -- mengevaluasi SATU
/// portfolio dengan bobot tetap (equal-weight), BEDA dari Optimizer/
/// Efficient Frontier yang MENCARI bobot optimal. Covariance/correlation
/// SEPENUHNYA dihitung backend.
class PortfolioMetricsTab extends ConsumerStatefulWidget {
  const PortfolioMetricsTab({super.key});

  @override
  ConsumerState<PortfolioMetricsTab> createState() =>
      _PortfolioMetricsTabState();
}

class _PortfolioMetricsTabState extends ConsumerState<PortfolioMetricsTab> {
  bool _isLoading = false;
  PortfolioMetricsResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  final List<TextEditingController> _symbolControllers = [
    TextEditingController(text: 'AAPL'),
    TextEditingController(text: 'MSFT'),
  ];
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    for (final c in _symbolControllers) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _run() async {
    if (_dataSource == _DataSource.real) {
      final symbols = _symbolControllers.map((c) => c.text.trim()).toList();
      if (symbols.any((s) => s.isEmpty) ||
          _startDate == null ||
          _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text(
                  'Isi semua symbol dan rentang tanggal terlebih dahulu.')),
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
      final repository = ref.read(portfolioTheoryRepositoryProvider);

      if (_dataSource == _DataSource.real) {
        final symbols = _symbolControllers.map((c) => c.text.trim()).toList();
        final weights =
            List.generate(symbols.length, (_) => 1.0 / symbols.length);
        final result = await repository.getPortfolioMetricsFromHistoricalData(
          symbols: symbols,
          startDate: _startDate!,
          endDate: _endDate!,
          weights: weights,
        );
        setState(() => _result = result);
      } else {
        final data = repository.generateSyntheticMarketData();
        final returnsMatrix = data['returnsMatrix'] as List<List<double>>;
        final numAssets = returnsMatrix.first.length;
        final weights = List.generate(numAssets, (_) => 1.0 / numAssets);

        final result = await repository.getPortfolioMetrics(
          returnsMatrix: returnsMatrix,
          weights: weights,
        );
        setState(() => _result = result);
      }
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menghitung metrik portfolio: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  void _addSymbol() {
    setState(() => _symbolControllers.add(TextEditingController()));
  }

  void _removeSymbol(int index) {
    setState(() {
      _symbolControllers[index].dispose();
      _symbolControllers.removeAt(index);
    });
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
                'Evaluasi expected return, variance, volatility, Sharpe ratio, serta '
                'covariance & correlation matrix untuk portfolio equal-weight.',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 12),
              SegmentedButton<_DataSource>(
                key: const Key('portfolioMetricsDataSourceSelector'),
                segments: const [
                  ButtonSegment(
                      value: _DataSource.demo, label: Text('Demo (synthetic)')),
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
                  'Demo memakai data sintetis (3 aset), BUKAN data pasar riil.',
                  style: AppTypography.metricSubLabel,
                ),
              ] else ...[
                Text(
                  'Return riil N-symbol diresolusi backend untuk symbol & rentang tanggal di '
                  'bawah ini.',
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
              ],
              const SizedBox(height: 20),
              FilledButton(
                key: const Key('portfolioMetricsRunButton'),
                onPressed: _isLoading ? null : _run,
                child: _isLoading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Evaluate Portfolio'),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Text(
                  _error!,
                  key: const Key('portfolioMetricsError'),
                  style: const TextStyle(color: AppColors.negative),
                ),
              if (_result != null) _buildResult(context, _result!),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, PortfolioMetricsResult result) {
    return Column(
      key: const Key('portfolioMetricsResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'PORTFOLIO METRICS',
          child: Column(
            children: [
              MetricRow(
                label: 'Expected Return',
                value: '${(result.expectedReturn * 100).toStringAsFixed(3)}%',
              ),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Variance', value: result.variance.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Volatility',
                  value: '${(result.volatility * 100).toStringAsFixed(3)}%'),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Sharpe Ratio',
                  value: result.sharpeRatio.toStringAsFixed(3)),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
            title: 'Covariance Matrix',
            child: _matrixTable(result.covarianceMatrix)),
        const SizedBox(height: 16),
        SectionCard(
            title: 'Correlation Matrix',
            child: _matrixTable(result.correlationMatrix)),
      ],
    );
  }

  Widget _matrixTable(List<List<double>> matrix) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        headingRowHeight: 36,
        dataRowMinHeight: 36,
        dataRowMaxHeight: 40,
        headingTextStyle: AppTypography.cardLabel,
        columns: [
          const DataColumn(label: Text('')),
          ...List.generate(
              matrix.length, (i) => DataColumn(label: Text('Asset ${i + 1}'))),
        ],
        rows: List.generate(
          matrix.length,
          (i) => DataRow(
            cells: [
              DataCell(Text('Asset ${i + 1}', style: AppTypography.cardLabel)),
              ...matrix[i].map((v) => DataCell(Text(
                    v.toStringAsFixed(4),
                    style: const TextStyle(
                        fontFamily: 'monospace',
                        color: AppColors.textSecondary,
                        fontSize: 12),
                  ))),
            ],
          ),
        ),
      ),
    );
  }
}

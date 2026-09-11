import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/multi_symbol_historical_data_selector.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/black_litterman_result.dart';
import '../../domain/optimized_portfolio.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

class _ViewRow {
  final TextEditingController symbolController;
  final TextEditingController viewReturnController;
  final TextEditingController confidenceController;

  _ViewRow(
      {String symbol = '', String viewReturn = '', String confidence = '0.7'})
      : symbolController = TextEditingController(text: symbol),
        viewReturnController = TextEditingController(text: viewReturn),
        confidenceController = TextEditingController(text: confidence);

  void dispose() {
    symbolController.dispose();
    viewReturnController.dispose();
    confidenceController.dispose();
  }
}

class OptimizerTab extends ConsumerStatefulWidget {
  const OptimizerTab({super.key});

  @override
  ConsumerState<OptimizerTab> createState() => _OptimizerTabState();
}

class _OptimizerTabState extends ConsumerState<OptimizerTab> {
  String _optimizationType = 'max_sharpe';
  bool _isLoading = false;
  OptimizedPortfolio? _result;
  BlackLittermanResult? _blResult;
  List<String> _resultLabels = const [];
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  final List<TextEditingController> _symbolControllers = [
    TextEditingController(text: 'AAPL'),
    TextEditingController(text: 'MSFT'),
  ];
  DateTime? _startDate;
  DateTime? _endDate;

  // Black-Litterman (Milestone 18) -- equilibrium weights (comma-
  // separated, satu per aset, TIDAK PERNAH diambil dari sumber
  // market-cap riil karena tidak ada di aplikasi ini -- caller yang
  // menentukan), risk aversion, tau, dan daftar view yang bisa
  // ditambah/dihapus.
  final _equilibriumWeightsController = TextEditingController(text: '0.5,0.5');
  final _riskAversionController = TextEditingController(text: '2.5');
  final _tauController = TextEditingController(text: '0.05');
  final List<_ViewRow> _viewRows = [];

  static const List<String> _demoAssetNames = [
    'Asset A (Aman)',
    'Asset B (Sedang)',
    'Asset C (Agresif)',
  ];

  @override
  void dispose() {
    for (final c in _symbolControllers) {
      c.dispose();
    }
    _equilibriumWeightsController.dispose();
    _riskAversionController.dispose();
    _tauController.dispose();
    for (final row in _viewRows) {
      row.dispose();
    }
    super.dispose();
  }

  List<double>? _parseCommaSeparated(String text) {
    try {
      return text.split(',').map((s) => double.parse(s.trim())).toList();
    } catch (_) {
      return null;
    }
  }

  List<BlackLittermanView> _collectViews() {
    return _viewRows
        .where((row) => row.symbolController.text.trim().isNotEmpty)
        .map((row) => BlackLittermanView(
              symbol: row.symbolController.text.trim(),
              viewReturn: double.parse(row.viewReturnController.text.trim()),
              confidence: double.parse(row.confidenceController.text.trim()),
            ))
        .toList();
  }

  Future<void> _optimize() async {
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

    List<double>? equilibriumWeights;
    List<BlackLittermanView> views = const [];
    if (_optimizationType == 'black_litterman') {
      equilibriumWeights =
          _parseCommaSeparated(_equilibriumWeightsController.text);
      if (equilibriumWeights == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content:
                  Text('Equilibrium weights harus berupa angka dipisah koma.')),
        );
        return;
      }
      try {
        views = _collectViews();
      } catch (_) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text(
                  'Periksa kembali view_return/confidence pada setiap view.')),
        );
        return;
      }
    }

    setState(() {
      _isLoading = true;
      _error = null;
      // Milestone 16 -- kalau optimasi sebelumnya sukses lalu re-run
      // GAGAL (mis. max_sharpe infeasible untuk symbol/rentang baru),
      // hasil LAMA tidak boleh tetap tampil berdampingan dengan pesan
      // error -- TIDAK PERNAH menampilkan hasil basi (stale result).
      _result = null;
      _blResult = null;
    });
    try {
      final repository = ref.read(portfolioTheoryRepositoryProvider);

      if (_optimizationType == 'black_litterman') {
        final riskAversion =
            double.tryParse(_riskAversionController.text) ?? 2.5;
        final tau = double.tryParse(_tauController.text) ?? 0.05;

        if (_dataSource == _DataSource.real) {
          final symbols = _symbolControllers.map((c) => c.text.trim()).toList();
          final result = await repository.runBlackLittermanFromHistoricalData(
            symbols: symbols,
            startDate: _startDate!,
            endDate: _endDate!,
            equilibriumWeights: equilibriumWeights!,
            views: views,
            riskAversion: riskAversion,
            tau: tau,
          );
          setState(() => _blResult = result);
        } else {
          final data = repository.generateSyntheticMarketData();
          final result = await repository.runBlackLitterman(
            symbols: _demoAssetNames,
            returnsMatrix: (data['returnsMatrix'] as List).cast<List<double>>(),
            equilibriumWeights: equilibriumWeights!,
            views: views,
            riskAversion: riskAversion,
            tau: tau,
          );
          setState(() => _blResult = result);
        }
        return;
      }

      if (_dataSource == _DataSource.real) {
        final symbols = _symbolControllers.map((c) => c.text.trim()).toList();
        final result = await repository.optimizePortfolioFromHistoricalData(
          symbols: symbols,
          startDate: _startDate!,
          endDate: _endDate!,
          optimizationType: _optimizationType,
        );
        setState(() {
          _result = result;
          _resultLabels = symbols;
        });
      } else {
        final data = repository.generateSyntheticMarketData();
        final result = await repository.optimizePortfolio(
          returnsMatrix: (data['returnsMatrix'] as List).cast<List<double>>(),
          optimizationType: _optimizationType,
          riskFreeRate: 0.02,
        );
        setState(() {
          _result = result;
          _resultLabels = _demoAssetNames;
        });
      }
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal optimasi: $e');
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

  void _addView() {
    setState(() => _viewRows.add(_ViewRow()));
  }

  void _removeView(int index) {
    setState(() {
      _viewRows[index].dispose();
      _viewRows.removeAt(index);
    });
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 500),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Portfolio Optimizer',
                style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            SegmentedButton<_DataSource>(
              key: const Key('optimizerDataSourceSelector'),
              segments: const [
                ButtonSegment(
                    value: _DataSource.demo, label: Text('Demo (synthetic)')),
                ButtonSegment(
                    value: _DataSource.real, label: Text('Real (historical)')),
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
                '3 aset sintetis dengan profil risiko berbeda -- synthetic/demo data, BUKAN '
                'data pasar riil.',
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
            const SizedBox(height: 16),
            SegmentedButton<String>(
              key: const Key('optimizerOptimizationTypeSelector'),
              segments: const [
                ButtonSegment(
                    value: 'min_variance', label: Text('Min Variance')),
                ButtonSegment(value: 'max_sharpe', label: Text('Max Sharpe')),
                ButtonSegment(value: 'risk_parity', label: Text('Risk Parity')),
                ButtonSegment(
                    value: 'black_litterman', label: Text('Black-Litterman')),
              ],
              selected: {_optimizationType},
              onSelectionChanged: (selection) {
                setState(() => _optimizationType = selection.first);
              },
            ),
            if (_optimizationType == 'risk_parity') ...[
              const SizedBox(height: 8),
              Text(
                'Risk Parity mencari bobot di mana setiap aset menyumbang porsi RISIKO yang '
                'kira-kira sama -- BUKAN bobot yang sama.',
                style: AppTypography.metricSubLabel,
              ),
            ],
            if (_optimizationType == 'black_litterman') ...[
              const SizedBox(height: 8),
              Text(
                'Black-Litterman menggabungkan return equilibrium (dari bobot equilibrium di '
                'bawah -- TIDAK ADA sumber market-cap riil di aplikasi ini, isi manual) dengan '
                'pandangan (views) investor untuk menghasilkan posterior return, lalu '
                'mengoptimalkan portfolio terhadapnya.',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 12),
              TextField(
                key: const Key('optimizerEquilibriumWeightsField'),
                controller: _equilibriumWeightsController,
                enabled: !_isLoading,
                decoration: const InputDecoration(
                  labelText:
                      'Equilibrium Weights (dipisah koma, satu per aset)',
                  hintText: '0.5,0.3,0.2',
                ),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('optimizerRiskAversionField'),
                      controller: _riskAversionController,
                      enabled: !_isLoading,
                      decoration: const InputDecoration(
                          labelText: 'Risk Aversion (delta)'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextField(
                      key: const Key('optimizerTauField'),
                      controller: _tauController,
                      enabled: !_isLoading,
                      decoration: const InputDecoration(labelText: 'Tau'),
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Text('Investor Views (opsional)',
                  style: Theme.of(context).textTheme.titleSmall),
              for (int i = 0; i < _viewRows.length; i++)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextField(
                          key: Key('optimizerViewSymbolField_$i'),
                          controller: _viewRows[i].symbolController,
                          enabled: !_isLoading,
                          decoration:
                              const InputDecoration(labelText: 'Symbol'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextField(
                          key: Key('optimizerViewReturnField_$i'),
                          controller: _viewRows[i].viewReturnController,
                          enabled: !_isLoading,
                          decoration:
                              const InputDecoration(labelText: 'View Return'),
                          keyboardType: const TextInputType.numberWithOptions(
                              decimal: true),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextField(
                          key: Key('optimizerViewConfidenceField_$i'),
                          controller: _viewRows[i].confidenceController,
                          enabled: !_isLoading,
                          decoration:
                              const InputDecoration(labelText: 'Confidence'),
                          keyboardType: const TextInputType.numberWithOptions(
                              decimal: true),
                        ),
                      ),
                      IconButton(
                        key: Key('optimizerRemoveViewButton_$i'),
                        icon: const Icon(Icons.remove_circle_outline),
                        onPressed: _isLoading ? null : () => _removeView(i),
                      ),
                    ],
                  ),
                ),
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  key: const Key('optimizerAddViewButton'),
                  onPressed: _isLoading ? null : _addView,
                  icon: const Icon(Icons.add),
                  label: const Text('Tambah View'),
                ),
              ),
            ],
            const SizedBox(height: 20),
            FilledButton(
              key: const Key('optimizerRunButton'),
              onPressed: _isLoading ? null : _optimize,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Optimasi Portfolio'),
            ),
            const SizedBox(height: 20),
            if (_error != null)
              Text(
                _error!,
                key: const Key('optimizerErrorMessage'),
                style: const TextStyle(color: AppColors.negative),
              ),
            if (_result != null)
              Container(
                key: const Key('optimizerResultCard'),
                child: _buildResultCard(context, _result!, _resultLabels),
              ),
            if (_blResult != null)
              Container(
                key: const Key('optimizerBlResultCard'),
                child: _buildBlResultCard(context, _blResult!),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildResultCard(
    BuildContext context,
    OptimizedPortfolio result,
    List<String> labels,
  ) {
    return SectionCard(
      title: 'OPTIMAL ALLOCATION',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (int i = 0; i < result.weights.length; i++) ...[
            if (i > 0) const Divider(color: AppColors.border, height: 24),
            MetricRow(
              label: i < labels.length ? labels[i] : 'Asset ${i + 1}',
              value: '${(result.weights[i] * 100).toStringAsFixed(1)}%',
            ),
          ],
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Expected Return',
              value: '${(result.expectedReturn * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Volatility',
              value: '${(result.volatility * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Sharpe Ratio',
              value: result.sharpeRatio.toStringAsFixed(3)),
          if (result.normalizedRiskContributions != null) ...[
            const Divider(color: AppColors.border, height: 24),
            const Text('Risk Contribution', style: AppTypography.cardLabel),
            const SizedBox(height: 4),
            const Text(
              'Porsi risiko portfolio yang disumbang tiap aset -- target Risk Parity adalah '
              'nilai yang kira-kira SAMA untuk semua aset.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: 8),
            for (int i = 0;
                i < result.normalizedRiskContributions!.length;
                i++) ...[
              if (i > 0) const Divider(color: AppColors.border, height: 24),
              MetricRow(
                label: i < labels.length ? labels[i] : 'Asset ${i + 1}',
                value:
                    '${(result.normalizedRiskContributions![i] * 100).toStringAsFixed(1)}%',
              ),
            ],
          ],
        ],
      ),
    );
  }

  Widget _buildBlResultCard(BuildContext context, BlackLittermanResult result) {
    return SectionCard(
      title: 'OPTIMAL ALLOCATION (BLACK-LITTERMAN)',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (int i = 0; i < result.weights.length; i++) ...[
            if (i > 0) const Divider(color: AppColors.border, height: 24),
            MetricRow(
              label: i < result.symbols.length
                  ? result.symbols[i]
                  : 'Asset ${i + 1}',
              value: '${(result.weights[i] * 100).toStringAsFixed(1)}%',
            ),
          ],
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Expected Return',
              value: '${(result.expectedReturn * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Volatility',
              value: '${(result.volatility * 100).toStringAsFixed(2)}%'),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Sharpe Ratio',
              value: result.sharpeRatio.toStringAsFixed(3)),
          const Divider(color: AppColors.border, height: 24),
          const Text('Equilibrium vs Posterior Returns',
              style: AppTypography.cardLabel),
          const SizedBox(height: 4),
          const Text(
            'Posterior return = equilibrium return yang sudah "digeser" oleh views investor.',
            style: AppTypography.metricSubLabel,
          ),
          const SizedBox(height: 8),
          for (int i = 0; i < result.symbols.length; i++) ...[
            if (i > 0) const Divider(color: AppColors.border, height: 24),
            MetricRow(
              label: result.symbols[i],
              value:
                  '${(result.equilibriumReturns[i] * 100).toStringAsFixed(2)}% -> '
                  '${(result.posteriorReturns[i] * 100).toStringAsFixed(2)}%',
            ),
          ],
        ],
      ),
    );
  }
}

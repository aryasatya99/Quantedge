import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/capm_result.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

class CapmTab extends ConsumerStatefulWidget {
  const CapmTab({super.key});

  @override
  ConsumerState<CapmTab> createState() => _CapmTabState();
}

class _CapmTabState extends ConsumerState<CapmTab> {
  final _assetSymbolController = TextEditingController(text: 'AAPL');
  final _marketSymbolController = TextEditingController(text: 'SPY');
  bool _isLoading = false;
  CapmResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _assetSymbolController.dispose();
    _marketSymbolController.dispose();
    super.dispose();
  }

  Future<void> _analyze() async {
    if (_dataSource == _DataSource.real) {
      final assetSymbol = _assetSymbolController.text.trim();
      final marketSymbol = _marketSymbolController.text.trim();
      if (assetSymbol.isEmpty ||
          marketSymbol.isEmpty ||
          _startDate == null ||
          _endDate == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text(
                  'Isi asset symbol, market symbol, dan rentang tanggal.')),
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

      final result = _dataSource == _DataSource.real
          ? await repository.analyzeCapmFromHistoricalData(
              assetSymbol: _assetSymbolController.text.trim(),
              marketSymbol: _marketSymbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
            )
          : await _runDemo(repository);
      setState(() => _result = result);
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal menganalisis: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<CapmResult> _runDemo(PortfolioTheoryRepository repository) async {
    final data = repository.generateSyntheticMarketData();
    return repository.analyzeCapm(
      assetReturns: data['assetB'] as List<double>,
      marketReturns: data['market'] as List<double>,
      riskFreeRate: 0.02,
    );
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
            Text('CAPM Analysis',
                style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            SegmentedButton<_DataSource>(
              key: const Key('capmDataSourceSelector'),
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
                'Menganalisis aset sintetis (Asset B) terhadap data pasar sintetis -- BUKAN '
                'data pasar riil.',
                style: AppTypography.metricSubLabel,
              ),
            ] else ...[
              Text(
                'Return riil diresolusi backend untuk asset symbol & market symbol di bawah '
                'ini, pada rentang tanggal yang sama.',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 16),
              HistoricalDataSelector(
                symbolController: _assetSymbolController,
                startDate: _startDate,
                endDate: _endDate,
                enabled: !_isLoading,
                onStartDateChanged: (d) => setState(() => _startDate = d),
                onEndDateChanged: (d) => setState(() => _endDate = d),
              ),
              const SizedBox(height: 12),
              TextField(
                key: const Key('capmMarketSymbolField'),
                controller: _marketSymbolController,
                enabled: !_isLoading,
                textCapitalization: TextCapitalization.characters,
                decoration: const InputDecoration(
                    labelText: 'Market Symbol', hintText: 'e.g. SPY'),
              ),
            ],
            const SizedBox(height: 20),
            FilledButton(
              key: const Key('capmRunButton'),
              onPressed: _isLoading ? null : _analyze,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Jalankan Analisis CAPM'),
            ),
            const SizedBox(height: 20),
            if (_error != null)
              Text(
                _error!,
                key: const Key('capmErrorMessage'),
                style: const TextStyle(color: AppColors.negative),
              ),
            if (_result != null)
              Container(
                key: const Key('capmResultCard'),
                child: _buildResultCard(context, _result!),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildResultCard(BuildContext context, CapmResult result) {
    return SectionCard(
      title: 'CAPM RESULT',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          MetricRow(label: 'Beta', value: result.beta.toStringAsFixed(4)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
            label: 'Expected Return (CAPM)',
            value: '${(result.expectedReturn * 100).toStringAsFixed(2)}%',
          ),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Alpha',
              value: '${(result.alpha * 100).toStringAsFixed(4)}%'),
          const SizedBox(height: 12),
          Text(
            result.beta > 1
                ? 'Beta > 1: aset lebih volatil dari pasar (agresif)'
                : 'Beta < 1: aset lebih defensif dibanding pasar',
            style: AppTypography.metricSubLabel,
          ),
        ],
      ),
    );
  }
}

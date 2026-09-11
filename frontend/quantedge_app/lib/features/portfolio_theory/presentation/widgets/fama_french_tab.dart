import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/fama_french_result.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

class FamaFrenchTab extends ConsumerStatefulWidget {
  const FamaFrenchTab({super.key});

  @override
  ConsumerState<FamaFrenchTab> createState() => _FamaFrenchTabState();
}

class _FamaFrenchTabState extends ConsumerState<FamaFrenchTab> {
  final _assetSymbolController = TextEditingController(text: 'AAPL');
  final _marketSymbolController = TextEditingController(text: 'SPY');
  final _smbController = TextEditingController();
  final _hmlController = TextEditingController();
  bool _isLoading = false;
  FamaFrenchResult? _result;
  String? _error;
  _DataSource _dataSource = _DataSource.demo;
  DateTime? _startDate;
  DateTime? _endDate;

  @override
  void dispose() {
    _assetSymbolController.dispose();
    _marketSymbolController.dispose();
    _smbController.dispose();
    _hmlController.dispose();
    super.dispose();
  }

  List<double>? _parseFactorInput(String text) {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return null;
    return trimmed.split(',').map((s) => double.parse(s.trim())).toList();
  }

  Future<void> _estimate() async {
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

    List<double>? smb;
    List<double>? hml;
    try {
      smb = _parseFactorInput(_smbController.text);
      hml = _parseFactorInput(_hmlController.text);
    } catch (_) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content: Text(
                'SMB/HML harus berupa angka dipisah koma, mis. 0.001,-0.002,0.003')),
      );
      return;
    }

    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final repository = ref.read(portfolioTheoryRepositoryProvider);

      final result = _dataSource == _DataSource.real
          ? await repository.estimateFamaFrenchFromHistoricalData(
              assetSymbol: _assetSymbolController.text.trim(),
              marketSymbol: _marketSymbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              smbReturns: smb,
              hmlReturns: hml,
            )
          : await _runDemo(repository, smb, hml);
      setState(() => _result = result);
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal mengestimasi: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<FamaFrenchResult> _runDemo(
    PortfolioTheoryRepository repository,
    List<double>? smbOverride,
    List<double>? hmlOverride,
  ) async {
    final data = repository.generateSyntheticMarketData();
    return repository.estimateFamaFrench(
      assetExcessReturns: data['assetB'] as List<double>,
      marketExcessReturns: data['market'] as List<double>,
      smbReturns: smbOverride ?? data['smb'] as List<double>,
      hmlReturns: hmlOverride ?? data['hml'] as List<double>,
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
            Text('Fama-French 3-Factor Model',
                style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 4),
            Text(
              'Regresi OLS: Market, SMB (size), HML (value) factors',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: 12),
            SegmentedButton<_DataSource>(
              key: const Key('famaFrenchDataSourceSelector'),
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
                'Asset & market excess returns sintetis (Asset B) -- BUKAN data pasar riil.',
                style: AppTypography.metricSubLabel,
              ),
            ] else ...[
              Text(
                'Asset & market excess returns diresolusi backend dari data historis riil untuk '
                'symbol di bawah ini.',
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
                key: const Key('famaFrenchMarketSymbolField'),
                controller: _marketSymbolController,
                enabled: !_isLoading,
                textCapitalization: TextCapitalization.characters,
                decoration: const InputDecoration(
                    labelText: 'Market Symbol', hintText: 'e.g. SPY'),
              ),
            ],
            const SizedBox(height: 16),
            Text(
              'SMB & HML tidak memiliki sumber data real terintegrasi di aplikasi ini (tidak ada '
              'integrasi Ken French Data Library) -- harus diisi manual, angka dipisah koma, di '
              'kedua mode. Kosongkan untuk memakai data sintetis default (hanya berlaku di mode Demo).',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: 8),
            TextField(
              key: const Key('famaFrenchSmbField'),
              controller: _smbController,
              enabled: !_isLoading,
              decoration: const InputDecoration(
                labelText: 'SMB returns (manual, dipisah koma)',
                hintText: '0.001,-0.002,0.003,...',
              ),
            ),
            const SizedBox(height: 8),
            TextField(
              key: const Key('famaFrenchHmlField'),
              controller: _hmlController,
              enabled: !_isLoading,
              decoration: const InputDecoration(
                labelText: 'HML returns (manual, dipisah koma)',
                hintText: '-0.001,0.0,0.002,...',
              ),
            ),
            const SizedBox(height: 20),
            FilledButton(
              key: const Key('famaFrenchRunButton'),
              onPressed: _isLoading ? null : _estimate,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Estimasi Model'),
            ),
            const SizedBox(height: 20),
            if (_error != null)
              Text(
                _error!,
                key: const Key('famaFrenchErrorMessage'),
                style: const TextStyle(color: AppColors.negative),
              ),
            if (_result != null)
              Container(
                key: const Key('famaFrenchResultCard'),
                child: _buildResultCard(context, _result!),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildResultCard(BuildContext context, FamaFrenchResult result) {
    return SectionCard(
      title: 'FAMA-FRENCH 3-FACTOR RESULT',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          MetricRow(label: 'Alpha', value: result.alpha.toStringAsFixed(6)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Beta Market',
              value: result.betaMarket.toStringAsFixed(4)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Beta SMB (Size)',
              value: result.betaSmb.toStringAsFixed(4)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Beta HML (Value)',
              value: result.betaHml.toStringAsFixed(4)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'R-Squared', value: result.rSquared.toStringAsFixed(4)),
          const Divider(color: AppColors.border, height: 24),
          MetricRow(
              label: 'Adjusted R-Squared',
              value: result.adjustedRSquared.toStringAsFixed(4)),
        ],
      ),
    );
  }
}

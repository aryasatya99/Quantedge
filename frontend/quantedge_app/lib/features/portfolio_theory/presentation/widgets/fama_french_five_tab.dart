import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/historical_data_selector.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/fama_french_five_result.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

/// POST /fama-french/five-factor/estimate(/historical) -- MKT-RF/SMB/HML/RMW/CMA.
/// SMB/HML/RMW/CMA HARUS disuplai caller secara manual di KEDUA mode --
/// aplikasi ini TIDAK punya sumber data SMB/HML/RMW/CMA historis
/// otomatis (lihat EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase
/// backend). Mode Real hanya meresolusi asset & market excess returns
/// dari data historis riil.
class FamaFrenchFiveTab extends ConsumerStatefulWidget {
  const FamaFrenchFiveTab({super.key});

  @override
  ConsumerState<FamaFrenchFiveTab> createState() => _FamaFrenchFiveTabState();
}

class _FamaFrenchFiveTabState extends ConsumerState<FamaFrenchFiveTab> {
  final _assetSymbolController = TextEditingController(text: 'AAPL');
  final _marketSymbolController = TextEditingController(text: 'SPY');
  final _smbController = TextEditingController();
  final _hmlController = TextEditingController();
  final _rmwController = TextEditingController();
  final _cmaController = TextEditingController();
  bool _isLoading = false;
  FamaFrenchFiveResult? _result;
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
    _rmwController.dispose();
    _cmaController.dispose();
    super.dispose();
  }

  List<double>? _parseFactorInput(String text) {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return null;
    return trimmed.split(',').map((s) => double.parse(s.trim())).toList();
  }

  Future<void> _run() async {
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

    List<double>? smb, hml, rmw, cma;
    try {
      smb = _parseFactorInput(_smbController.text);
      hml = _parseFactorInput(_hmlController.text);
      rmw = _parseFactorInput(_rmwController.text);
      cma = _parseFactorInput(_cmaController.text);
    } catch (_) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content: Text('SMB/HML/RMW/CMA harus berupa angka dipisah koma.')),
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
          ? await repository.estimateFamaFrenchFiveFromHistoricalData(
              assetSymbol: _assetSymbolController.text.trim(),
              marketSymbol: _marketSymbolController.text.trim(),
              startDate: _startDate!,
              endDate: _endDate!,
              smbReturns: smb,
              hmlReturns: hml,
              rmwReturns: rmw,
              cmaReturns: cma,
            )
          : await _runDemo(repository, smb, hml, rmw, cma);
      setState(() => _result = result);
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(
          () => _error = 'Gagal menjalankan estimasi Fama-French 5-Factor: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<FamaFrenchFiveResult> _runDemo(
    PortfolioTheoryRepository repository,
    List<double>? smbOverride,
    List<double>? hmlOverride,
    List<double>? rmwOverride,
    List<double>? cmaOverride,
  ) async {
    final data = repository.generateSyntheticMarketData();
    return repository.estimateFamaFrenchFive(
      assetExcessReturns: data['assetB'] as List<double>,
      marketExcessReturns: data['market'] as List<double>,
      smbReturns: smbOverride ?? data['smb'] as List<double>,
      hmlReturns: hmlOverride ?? data['hml'] as List<double>,
      rmwReturns: rmwOverride ?? data['rmw'] as List<double>,
      cmaReturns: cmaOverride ?? data['cma'] as List<double>,
    );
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
                'Model Fama-French 5-Factor (MKT-RF, SMB, HML, RMW, CMA). SMB/HML/RMW/CMA '
                'harus disuplai secara manual di kedua mode -- aplikasi ini tidak punya '
                'sumber data historis otomatis untuk keempat faktor tersebut.',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 12),
              SegmentedButton<_DataSource>(
                key: const Key('famaFrenchFiveDataSourceSelector'),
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
                  'Asset & market excess returns sintetis (Asset B) -- BUKAN data pasar riil.',
                  style: AppTypography.metricSubLabel,
                ),
              ] else ...[
                Text(
                  'Asset & market excess returns diresolusi backend dari data historis riil '
                  'untuk symbol di bawah ini.',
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
                  key: const Key('famaFrenchFiveMarketSymbolField'),
                  controller: _marketSymbolController,
                  enabled: !_isLoading,
                  textCapitalization: TextCapitalization.characters,
                  decoration: const InputDecoration(
                      labelText: 'Market Symbol', hintText: 'e.g. SPY'),
                ),
              ],
              const SizedBox(height: 16),
              Text(
                'SMB/HML/RMW/CMA (manual, angka dipisah koma). Kosongkan untuk memakai data '
                'sintetis default (hanya berlaku di mode Demo).',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('famaFrenchFiveSmbField'),
                controller: _smbController,
                enabled: !_isLoading,
                decoration: const InputDecoration(
                    labelText: 'SMB returns', hintText: '0.001,-0.002,...'),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('famaFrenchFiveHmlField'),
                controller: _hmlController,
                enabled: !_isLoading,
                decoration: const InputDecoration(
                    labelText: 'HML returns', hintText: '-0.001,0.0,...'),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('famaFrenchFiveRmwField'),
                controller: _rmwController,
                enabled: !_isLoading,
                decoration: const InputDecoration(
                    labelText: 'RMW returns', hintText: '0.0005,-0.001,...'),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('famaFrenchFiveCmaField'),
                controller: _cmaController,
                enabled: !_isLoading,
                decoration: const InputDecoration(
                    labelText: 'CMA returns', hintText: '-0.0002,0.0004,...'),
              ),
              const SizedBox(height: 20),
              FilledButton(
                key: const Key('famaFrenchFiveRunButton'),
                onPressed: _isLoading ? null : _run,
                child: _isLoading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Estimate FF5'),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Text(
                  _error!,
                  key: const Key('famaFrenchFiveError'),
                  style: const TextStyle(color: AppColors.negative),
                ),
              if (_result != null) _buildResult(context, _result!),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, FamaFrenchFiveResult result) {
    return Column(
      key: const Key('famaFrenchFiveResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'FF5 ESTIMATION',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              MetricRow(label: 'Alpha', value: result.alpha.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Beta (Market)',
                  value: result.betaMarket.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Beta (SMB)',
                  value: result.betaSmb.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Beta (HML)',
                  value: result.betaHml.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Beta (RMW)',
                  value: result.betaRmw.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Beta (CMA)',
                  value: result.betaCma.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'R²', value: result.rSquared.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Adjusted R²',
                  value: result.adjustedRSquared.toStringAsFixed(4)),
            ],
          ),
        ),
      ],
    );
  }
}

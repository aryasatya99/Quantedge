import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:fl_chart/fl_chart.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/multi_symbol_historical_data_selector.dart';
import '../../../../core/widgets/section_card.dart';
import '../../data/portfolio_theory_repository.dart';
import '../../domain/frontier_point.dart';
import '../providers/portfolio_theory_provider.dart';

enum _DataSource { demo, real }

class EfficientFrontierTab extends ConsumerStatefulWidget {
  const EfficientFrontierTab({super.key});

  @override
  ConsumerState<EfficientFrontierTab> createState() =>
      _EfficientFrontierTabState();
}

class _EfficientFrontierTabState extends ConsumerState<EfficientFrontierTab> {
  bool _isLoading = false;
  List<FrontierPoint>? _points;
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

  Future<void> _buildFrontier() async {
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

      final points = _dataSource == _DataSource.real
          ? await repository.getEfficientFrontierFromHistoricalData(
              symbols: _symbolControllers.map((c) => c.text.trim()).toList(),
              startDate: _startDate!,
              endDate: _endDate!,
              numPoints: 20,
            )
          : await _buildDemoFrontier(repository);
      setState(() => _points = points);
    } on PortfolioTheoryDataUnavailableException catch (e) {
      setState(() => _error = e.reason);
    } catch (e) {
      setState(() => _error = 'Gagal membangun frontier: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<List<FrontierPoint>> _buildDemoFrontier(
      PortfolioTheoryRepository repository) async {
    final data = repository.generateSyntheticMarketData();
    return repository.getEfficientFrontier(
      returnsMatrix: (data['returnsMatrix'] as List).cast<List<double>>(),
      numPoints: 20,
    );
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
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 700),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Efficient Frontier',
                style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            SegmentedButton<_DataSource>(
              key: const Key('efficientFrontierDataSourceSelector'),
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
                'Kurva kombinasi portfolio optimal (risiko vs return) dari 3 aset sintetis '
                '-- BUKAN data pasar riil.',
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
              key: const Key('efficientFrontierRunButton'),
              onPressed: _isLoading ? null : _buildFrontier,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Bangun Efficient Frontier'),
            ),
            const SizedBox(height: 20),
            if (_error != null)
              Text(
                _error!,
                key: const Key('efficientFrontierErrorMessage'),
                style: const TextStyle(color: AppColors.negative),
              ),
            if (_points != null) ...[
              SectionCard(
                title: 'EFFICIENT FRONTIER',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SizedBox(
                      key: const Key('efficientFrontierChart'),
                      height: 350,
                      child: _buildScatterChart(context, _points!),
                    ),
                    const SizedBox(height: 16),
                    const Text(
                      'Setiap titik = 1 portfolio optimal untuk target return tertentu. '
                      'Sumbu X = Volatility (risiko), Sumbu Y = Expected Return.',
                      style: AppTypography.metricSubLabel,
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildScatterChart(BuildContext context, List<FrontierPoint> points) {
    final spots = points
        .map((p) => ScatterSpot(p.volatility * 100, p.targetReturn * 100))
        .toList();

    return ScatterChart(
      ScatterChartData(
        scatterSpots: spots,
        minX: 0,
        titlesData: const FlTitlesData(
          topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
          rightTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(showTitles: true, reservedSize: 32),
          ),
          leftTitles: AxisTitles(
            sideTitles: SideTitles(showTitles: true, reservedSize: 48),
          ),
        ),
        gridData: const FlGridData(show: true),
        borderData: FlBorderData(show: true),
      ),
    );
  }
}

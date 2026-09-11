import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../backtesting/presentation/widgets/equity_curve_chart.dart';
import '../../domain/event_driven_backtest_result.dart';
import '../providers/event_driven_backtest_provider.dart';
import '../widgets/backtest_trade_table.dart';
import '../widgets/drawdown_curve_chart.dart';

const List<String> _timeframes = ['1m', '5m', '15m', '30m', '1h', '4h', '1D'];
const List<String> _strategies = ['sma_crossover', 'ema_crossover', 'rsi_mean_reversion'];
const List<String> _sizingMethods = ['fixed_fraction', 'fixed_cash'];

String _strategyLabel(String value) {
  switch (value) {
    case 'sma_crossover':
      return 'SMA Crossover';
    case 'ema_crossover':
      return 'EMA Crossover';
    case 'rsi_mean_reversion':
      return 'RSI Mean Reversion';
    default:
      return value;
  }
}

/// Event-Driven Backtesting page -- discrete, next-bar-open execution
/// engine (POST /api/v1/backtests), distinct from the existing
/// return-based Backtesting feature. Reuses SectionCard/KpiCard/
/// KpiGrid/AppColors/AppSpacing/AppTypography and the existing
/// EquityCurveChart -- no new design system.
class EventDrivenBacktestPage extends ConsumerStatefulWidget {
  const EventDrivenBacktestPage({super.key});

  @override
  ConsumerState<EventDrivenBacktestPage> createState() => _EventDrivenBacktestPageState();
}

class _EventDrivenBacktestPageState extends ConsumerState<EventDrivenBacktestPage> {
  final _symbolController = TextEditingController(text: 'BINANCE:BTCUSDT');
  final _initialCapitalController = TextEditingController(text: '10000');
  final _commissionController = TextEditingController(text: '0.10');
  final _slippageController = TextEditingController(text: '0.05');
  final _positionSizeController = TextEditingController(text: '10');
  final _fastPeriodController = TextEditingController(text: '20');
  final _slowPeriodController = TextEditingController(text: '50');
  final _rsiPeriodController = TextEditingController(text: '14');
  final _oversoldController = TextEditingController(text: '30');
  final _overboughtController = TextEditingController(text: '70');
  final _benchmarkController = TextEditingController();

  String _timeframe = '1D';
  String _strategy = 'ema_crossover';
  String _sizingMethod = 'fixed_fraction';
  final DateTime _startDate = DateTime.now().subtract(const Duration(days: 365));
  final DateTime _endDate = DateTime.now();

  bool _isLoading = false;
  String? _errorMessage;
  BacktestRunResult? _result;

  @override
  void dispose() {
    _symbolController.dispose();
    _initialCapitalController.dispose();
    _commissionController.dispose();
    _slippageController.dispose();
    _positionSizeController.dispose();
    _fastPeriodController.dispose();
    _slowPeriodController.dispose();
    _rsiPeriodController.dispose();
    _oversoldController.dispose();
    _overboughtController.dispose();
    _benchmarkController.dispose();
    super.dispose();
  }

  Map<String, dynamic> _strategyParameters() {
    switch (_strategy) {
      case 'rsi_mean_reversion':
        return {
          'rsi_period': int.tryParse(_rsiPeriodController.text) ?? 14,
          'oversold': double.tryParse(_oversoldController.text) ?? 30,
          'overbought': double.tryParse(_overboughtController.text) ?? 70,
        };
      case 'sma_crossover':
      case 'ema_crossover':
      default:
        return {
          'fast_period': int.tryParse(_fastPeriodController.text) ?? 20,
          'slow_period': int.tryParse(_slowPeriodController.text) ?? 50,
        };
    }
  }

  Future<void> _runBacktest() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final repository = ref.read(eventDrivenBacktestRepositoryProvider);
      final result = await repository.run(
        symbol: _symbolController.text.trim(),
        timeframe: _timeframe,
        startDate: _startDate,
        endDate: _endDate,
        initialCapital: double.parse(_initialCapitalController.text),
        strategy: _strategy,
        strategyParameters: _strategyParameters(),
        commission: (double.tryParse(_commissionController.text) ?? 0) / 100,
        slippage: (double.tryParse(_slippageController.text) ?? 0) / 100,
        positionSizingMethod: _sizingMethod,
        positionSize: _sizingMethod == 'fixed_fraction'
            ? (double.tryParse(_positionSizeController.text) ?? 10) / 100
            : double.tryParse(_positionSizeController.text) ?? 1000,
        benchmark: _benchmarkController.text.trim().isEmpty
            ? null
            : _benchmarkController.text.trim(),
      );
      setState(() {
        _result = result;
        _isLoading = false;
      });
    } on BacktestUnavailableException catch (e) {
      setState(() {
        _errorMessage = e.reason;
        _isLoading = false;
      });
    } catch (e) {
      setState(() {
        _errorMessage = 'Backtest failed: $e';
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Event-Driven Backtesting',
            style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 20,
                fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(
            'Discrete, next-bar-open execution engine. Backtested historical '
            'performance does not guarantee future results.',
            style: AppTypography.metricSubLabel,
          ),
          const SizedBox(height: AppSpacing.lg),
          _buildConfigSection(),
          if (_errorMessage != null) ...[
            const SizedBox(height: AppSpacing.md),
            Container(
              key: const Key('backtestErrorMessage'),
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: AppColors.negative.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: AppColors.negative),
              ),
              child: Text(_errorMessage!,
                  style: AppTypography.metricSubLabel.copyWith(color: AppColors.negative)),
            ),
          ],
          if (_result != null) ...[
            const SizedBox(height: AppSpacing.lg),
            _buildPerformanceSection(_result!.summary),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'EQUITY CURVE',
              child: SizedBox(
                height: 300,
                child: EquityCurveChart(
                  equityCurve: _result!.equityCurve.map((s) => s.totalEquity).toList(),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'DRAWDOWN',
              child: SizedBox(
                height: 200,
                child: DrawdownCurveChart(drawdownCurve: _result!.drawdownCurve),
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            SectionCard(
              title: 'TRADES (${_result!.trades.length})',
              child: BacktestTradeTable(trades: _result!.trades),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildConfigSection() {
    return SectionCard(
      title: 'BACKTEST CONFIGURATION',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: AppSpacing.md,
            runSpacing: AppSpacing.md,
            children: [
              _textField('Symbol', _symbolController, key: 'backtestSymbolField'),
              _dropdown('Timeframe', _timeframe, _timeframes, (v) => setState(() => _timeframe = v!),
                  key: 'backtestTimeframeSelector'),
              _dropdown(
                  'Strategy',
                  _strategy,
                  _strategies,
                  (v) => setState(() => _strategy = v!),
                  labelBuilder: _strategyLabel,
                  key: 'backtestStrategySelector'),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          Wrap(
            spacing: AppSpacing.md,
            runSpacing: AppSpacing.md,
            children: _strategyParameterFields(),
          ),
          const SizedBox(height: AppSpacing.md),
          Wrap(
            spacing: AppSpacing.md,
            runSpacing: AppSpacing.md,
            children: [
              _textField('Initial Capital (\$)', _initialCapitalController,
                  key: 'backtestInitialCapitalField'),
              _textField('Commission (%)', _commissionController, key: 'backtestCommissionField'),
              _textField('Slippage (%)', _slippageController, key: 'backtestSlippageField'),
              _dropdown('Position Sizing', _sizingMethod, _sizingMethods,
                  (v) => setState(() => _sizingMethod = v!),
                  labelBuilder: (v) => v == 'fixed_fraction' ? 'Fixed Fraction' : 'Fixed Cash',
                  key: 'backtestSizingMethodSelector'),
              _textField(
                  _sizingMethod == 'fixed_fraction' ? 'Position Size (%)' : 'Position Size (\$)',
                  _positionSizeController,
                  key: 'backtestPositionSizeField'),
              _textField('Benchmark (optional)', _benchmarkController,
                  key: 'backtestBenchmarkField'),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          SizedBox(
            width: 200,
            child: ElevatedButton(
              key: const Key('runBacktestButton'),
              onPressed: _isLoading ? null : _runBacktest,
              child: _isLoading
                  ? const SizedBox(
                      height: 18,
                      width: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('RUN BACKTEST'),
            ),
          ),
        ],
      ),
    );
  }

  List<Widget> _strategyParameterFields() {
    if (_strategy == 'rsi_mean_reversion') {
      return [
        _textField('RSI Period', _rsiPeriodController, key: 'backtestRsiPeriodField'),
        _textField('Oversold', _oversoldController, key: 'backtestOversoldField'),
        _textField('Overbought', _overboughtController, key: 'backtestOverboughtField'),
      ];
    }
    return [
      _textField('Fast Period', _fastPeriodController, key: 'backtestFastPeriodField'),
      _textField('Slow Period', _slowPeriodController, key: 'backtestSlowPeriodField'),
    ];
  }

  Widget _textField(String label, TextEditingController controller, {required String key}) {
    return SizedBox(
      width: 180,
      child: TextField(
        key: Key(key),
        controller: controller,
        decoration: InputDecoration(labelText: label, isDense: true),
      ),
    );
  }

  Widget _dropdown(
    String label,
    String value,
    List<String> options,
    ValueChanged<String?> onChanged, {
    required String key,
    String Function(String)? labelBuilder,
  }) {
    return SizedBox(
      width: 180,
      child: DropdownButtonFormField<String>(
        key: Key(key),
        initialValue: value,
        isExpanded: true,
        decoration: InputDecoration(labelText: label, isDense: true),
        items: options
            .map((o) => DropdownMenuItem(
                  value: o,
                  child: Text(
                    labelBuilder?.call(o) ?? o,
                    overflow: TextOverflow.ellipsis,
                  ),
                ))
            .toList(),
        onChanged: onChanged,
      ),
    );
  }

  Widget _buildPerformanceSection(BacktestSummary summary) {
    return SectionCard(
      title: 'PERFORMANCE',
      child: KpiGrid(
        cards: [
          KpiCard(
            label: 'Total Return',
            value: '${(summary.totalReturn * 100).toStringAsFixed(2)}%',
            accentColor: AppColors.deltaColor(summary.totalReturn),
          ),
          KpiCard(
            label: 'CAGR',
            value: '${(summary.cagr * 100).toStringAsFixed(2)}%',
            accentColor: AppColors.deltaColor(summary.cagr),
          ),
          KpiCard(label: 'Sharpe', value: summary.sharpeRatio.toStringAsFixed(2)),
          KpiCard(label: 'Sortino', value: summary.sortinoRatio.toStringAsFixed(2)),
          KpiCard(
            label: 'Max Drawdown',
            value: '${(summary.maxDrawdown * 100).toStringAsFixed(2)}%',
            accentColor: AppColors.negative,
          ),
          KpiCard(label: 'Calmar', value: summary.calmarRatio.toStringAsFixed(2)),
          KpiCard(
            label: 'Win Rate',
            value: '${(summary.winRate * 100).toStringAsFixed(1)}%',
          ),
          KpiCard(
            label: 'Profit Factor',
            value: summary.profitFactor?.toStringAsFixed(2) ?? 'N/A',
          ),
          KpiCard(label: 'Total Trades', value: '${summary.totalTrades}'),
          KpiCard(
            label: 'Final Equity',
            value: '\$${summary.finalEquity.toStringAsFixed(2)}',
          ),
          if (summary.benchmarkReturn != null)
            KpiCard(
              label: 'Benchmark Return',
              value: '${(summary.benchmarkReturn! * 100).toStringAsFixed(2)}%',
            ),
          if (summary.excessReturn != null)
            KpiCard(
              label: 'Excess Return',
              value: '${(summary.excessReturn! * 100).toStringAsFixed(2)}%',
              accentColor: AppColors.deltaColor(summary.excessReturn!),
            ),
        ],
      ),
    );
  }
}

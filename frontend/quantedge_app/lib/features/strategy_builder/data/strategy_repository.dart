import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../../backtesting/domain/backtest_result.dart';
import '../domain/historical_backtest_result.dart';
import '../domain/ml_model_detail.dart';
import '../domain/ml_model_summary.dart';
import '../domain/strategy_definition.dart';

class StrategyRepository {
  final Dio _dio;

  StrategyRepository(this._dio);

  Map<String, dynamic> _requestBody({
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) {
    return {
      'name': name,
      'description': description,
      'symbol': symbol,
      'timeframe': timeframe,
      'entry_rule': entryRule.toJson(),
      'exit_rule': exitRule.toJson(),
      'position_sizing': positionSizing.toJson(),
    };
  }

  Future<List<StrategyDefinition>> listStrategies() async {
    final response = await _dio.get('${AppConstants.baseUrl}/strategies');
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map(
            (json) => StrategyDefinition.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  Future<StrategyDefinition> getStrategy(String id) async {
    final response = await _dio.get('${AppConstants.baseUrl}/strategies/$id');
    return StrategyDefinition.fromJson(response.data as Map<String, dynamic>);
  }

  Future<StrategyDefinition> createStrategy({
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/strategies',
      data: _requestBody(
        name: name,
        description: description,
        symbol: symbol,
        timeframe: timeframe,
        entryRule: entryRule,
        exitRule: exitRule,
        positionSizing: positionSizing,
      ),
    );
    return StrategyDefinition.fromJson(response.data as Map<String, dynamic>);
  }

  Future<StrategyDefinition> updateStrategy({
    required String id,
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) async {
    final response = await _dio.put(
      '${AppConstants.baseUrl}/strategies/$id',
      data: _requestBody(
        name: name,
        description: description,
        symbol: symbol,
        timeframe: timeframe,
        entryRule: entryRule,
        exitRule: exitRule,
        positionSizing: positionSizing,
      ),
    );
    return StrategyDefinition.fromJson(response.data as Map<String, dynamic>);
  }

  Future<void> deleteStrategy(String id) async {
    await _dio.delete('${AppConstants.baseUrl}/strategies/$id');
  }

  Future<BacktestResult> backtestStrategy({
    required String id,
    required List<double> prices,
    required double initialCapital,
    double transactionCostPct = 0.0,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/strategies/$id/backtest',
      data: {
        'prices': prices,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
      },
    );
    return BacktestResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// Format YYYY-MM-DD (kontrak backend) -- ditulis manual (bukan
  /// pakai package intl), mengikuti pola yang sama dengan
  /// EconomicCalendarRepository/NewsRepository/ReportsRepository.
  static String _formatDate(DateTime date) {
    final year = date.year.toString().padLeft(4, '0');
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    return '$year-$month-$day';
  }

  Future<HistoricalBacktestResult> backtestStrategyFromHistoricalData({
    required String id,
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/strategies/$id/backtest/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
      },
    );
    return HistoricalBacktestResult.fromJson(
        response.data as Map<String, dynamic>);
  }

  /// Model discovery (GET /ml/models) -- model bersifat GLOBAL (bukan
  /// milik user), TIDAK memerlukan header auth. `symbol` opsional untuk
  /// memfilter hasil ke satu symbol strategi.
  Future<List<MLModelSummary>> getMlModels({String? symbol}) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/ml/models',
      queryParameters:
          symbol != null && symbol.isNotEmpty ? {'symbol': symbol} : null,
    );
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => MLModelSummary.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  /// Model detail (GET /ml/models/{symbol}/{model_name}) -- metadata +
  /// metrik evaluasi AMAN untuk satu model, bersifat GLOBAL/publik
  /// (TIDAK memerlukan header auth), konsisten dengan getMlModels.
  Future<MLModelDetail> getMlModelDetail({
    required String symbol,
    required String modelName,
  }) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/ml/models/${Uri.encodeComponent(symbol)}/${Uri.encodeComponent(modelName)}',
    );
    return MLModelDetail.fromJson(response.data as Map<String, dynamic>);
  }
}

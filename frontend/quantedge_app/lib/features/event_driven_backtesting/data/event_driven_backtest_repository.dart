import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/event_driven_backtest_result.dart';

class EventDrivenBacktestRepository {
  final Dio _dio;

  EventDrivenBacktestRepository(this._dio);

  /// POST /backtests -- discrete, next-bar-open event-driven engine.
  /// Throws [BacktestUnavailableException] when the backend returns
  /// `status: UNAVAILABLE` (bad symbol/vendor error/too little data).
  Future<BacktestRunResult> run({
    required String symbol,
    required String timeframe,
    required DateTime startDate,
    required DateTime endDate,
    required double initialCapital,
    required String strategy,
    required Map<String, dynamic> strategyParameters,
    required double commission,
    required double slippage,
    required String positionSizingMethod,
    required double positionSize,
    String? benchmark,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/backtests',
      data: {
        'symbol': symbol,
        'timeframe': timeframe,
        'start_date': _dateOnly(startDate),
        'end_date': _dateOnly(endDate),
        'initial_capital': initialCapital,
        'strategy': strategy,
        'strategy_parameters': strategyParameters,
        'commission': commission,
        'slippage': slippage,
        'position_sizing_method': positionSizingMethod,
        'position_size': positionSize,
        if (benchmark != null && benchmark.isNotEmpty) 'benchmark': benchmark,
      },
    );

    final body = response.data as Map<String, dynamic>;
    if (body['status'] != 'AVAILABLE') {
      throw BacktestUnavailableException(
        (body['reason'] as String?) ?? 'Historical data unavailable',
      );
    }
    return BacktestRunResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  String _dateOnly(DateTime date) =>
      '${date.year.toString().padLeft(4, '0')}-'
      '${date.month.toString().padLeft(2, '0')}-'
      '${date.day.toString().padLeft(2, '0')}';
}

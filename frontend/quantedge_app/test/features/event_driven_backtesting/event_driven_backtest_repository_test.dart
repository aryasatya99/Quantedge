// Unit tests: EventDrivenBacktestRepository (POST /api/v1/backtests)

import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/event_driven_backtesting/data/event_driven_backtest_repository.dart';
import 'package:quantedge_app/features/event_driven_backtesting/domain/event_driven_backtest_result.dart';

class _StaticAdapter implements HttpClientAdapter {
  _StaticAdapter(this.statusCode, this.body);

  final int statusCode;
  final Map<String, dynamic> body;
  RequestOptions? lastRequest;

  @override
  void close({bool force = false}) {}

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    lastRequest = options;
    return ResponseBody.fromString(
      json.encode(body),
      statusCode,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }
}

Map<String, dynamic> _availableBody() => {
      'status': 'AVAILABLE',
      'reason': null,
      'observations_used': 150,
      'result': {
        'summary': {
          'initial_capital': 10000.0,
          'final_equity': 12000.0,
          'total_return': 0.2,
          'cagr': 0.2,
          'annualized_volatility': 0.1,
          'sharpe_ratio': 1.5,
          'sortino_ratio': 2.0,
          'calmar_ratio': 1.0,
          'max_drawdown': -0.1,
          'max_drawdown_duration_bars': 5,
          'total_trades': 3,
          'winning_trades': 2,
          'losing_trades': 1,
          'win_rate': 0.667,
          'average_win': 100.0,
          'average_loss': -50.0,
          'profit_factor': 4.0,
          'expectancy': 50.0,
          'average_holding_period_bars': 3.0,
          'benchmark_return': null,
          'excess_return': null,
        },
        'equity_curve': [
          {
            'timestamp': '2026-01-01T00:00:00+00:00',
            'cash': 10000.0,
            'position_value': 0.0,
            'total_equity': 10000.0,
            'period_return': 0.0,
            'cumulative_return': 0.0,
            'drawdown': 0.0,
          },
        ],
        'drawdown_curve': [0.0, -0.05],
        'trades': [],
        'orders': [],
      },
    };

void main() {
  test('run() sends correctly-shaped request body and parses AVAILABLE result', () async {
    final dio = Dio()..httpClientAdapter = _StaticAdapter(200, _availableBody());
    final repository = EventDrivenBacktestRepository(dio);

    final result = await repository.run(
      symbol: 'BINANCE:BTCUSDT',
      timeframe: '1h',
      startDate: DateTime(2026, 1, 1),
      endDate: DateTime(2026, 6, 1),
      initialCapital: 10000,
      strategy: 'ema_crossover',
      strategyParameters: {'fast_period': 20, 'slow_period': 50},
      commission: 0.001,
      slippage: 0.0005,
      positionSizingMethod: 'fixed_fraction',
      positionSize: 0.1,
    );

    expect(result.summary.finalEquity, 12000.0);
    expect(result.summary.totalTrades, 3);
    expect(result.drawdownCurve, [0.0, -0.05]);

    final adapter = dio.httpClientAdapter as _StaticAdapter;
    final sentData = adapter.lastRequest!.data as Map<String, dynamic>;
    expect(sentData['symbol'], 'BINANCE:BTCUSDT');
    expect(sentData['timeframe'], '1h');
    expect(sentData['start_date'], '2026-01-01');
    expect(sentData['strategy'], 'ema_crossover');
    expect(sentData['strategy_parameters'], {'fast_period': 20, 'slow_period': 50});
    expect(sentData.containsKey('benchmark'), isFalse);
  });

  test('run() throws BacktestUnavailableException when status is UNAVAILABLE', () async {
    final dio = Dio()
      ..httpClientAdapter = _StaticAdapter(200, {
        'status': 'UNAVAILABLE',
        'reason': 'Only 10 observations available',
        'observations_used': 10,
        'result': null,
      });
    final repository = EventDrivenBacktestRepository(dio);

    expect(
      () => repository.run(
        symbol: 'BINANCE:BTCUSDT',
        timeframe: '1D',
        startDate: DateTime(2026, 1, 1),
        endDate: DateTime(2026, 6, 1),
        initialCapital: 10000,
        strategy: 'sma_crossover',
        strategyParameters: {'fast_period': 5, 'slow_period': 15},
        commission: 0,
        slippage: 0,
        positionSizingMethod: 'fixed_fraction',
        positionSize: 0.1,
      ),
      throwsA(isA<BacktestUnavailableException>()),
    );
  });

  test('run() includes benchmark in the request body only when provided', () async {
    final dio = Dio()..httpClientAdapter = _StaticAdapter(200, _availableBody());
    final repository = EventDrivenBacktestRepository(dio);

    await repository.run(
      symbol: 'BINANCE:BTCUSDT',
      timeframe: '1D',
      startDate: DateTime(2026, 1, 1),
      endDate: DateTime(2026, 6, 1),
      initialCapital: 10000,
      strategy: 'sma_crossover',
      strategyParameters: {'fast_period': 5, 'slow_period': 15},
      commission: 0,
      slippage: 0,
      positionSizingMethod: 'fixed_fraction',
      positionSize: 0.1,
      benchmark: 'SPY',
    );

    final adapter = dio.httpClientAdapter as _StaticAdapter;
    final sentData = adapter.lastRequest!.data as Map<String, dynamic>;
    expect(sentData['benchmark'], 'SPY');
  });
}

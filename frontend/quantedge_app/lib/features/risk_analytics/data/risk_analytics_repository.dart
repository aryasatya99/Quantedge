import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/monte_carlo_result.dart';
import '../domain/stress_test_result.dart';
import '../domain/var_result.dart';

/// Dilempar oleh [RiskAnalyticsRepository.calculateVarFromHistoricalData]
/// kalau backend mengembalikan status UNAVAILABLE (bukan error HTTP)
/// -- mis. Massive rate limit/auth/network, symbol tidak valid, atau
/// observasi historis tidak cukup. `reason` adalah pesan APA ADANYA
/// dari backend, TIDAK PERNAH dikarang di sini.
class RiskDataUnavailableException implements Exception {
  final String reason;
  const RiskDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class RiskAnalyticsRepository {
  final Dio _dio;

  RiskAnalyticsRepository(this._dio);

  Future<VarResult> calculateVar({
    required List<double> returns,
    double confidenceLevel = 0.95,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/risk/var',
      data: {'returns': returns, 'confidence_level': confidenceLevel},
    );
    return VarResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /risk/var/historical (SUDAH ADA di backend sejak sebelum
  /// milestone ini -- gap-nya murni di sisi Flutter) -- SAMA PERSIS
  /// dengan calculateVar() di atas, kecuali `returns` diganti
  /// `symbol`/`startDate`/`endDate` (return diresolusi backend lewat
  /// GetReturnSeriesUseCase yang SUDAH ADA, BUKAN dihitung ulang di
  /// Flutter). Melempar [RiskDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<VarResult> calculateVarFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double confidenceLevel = 0.95,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/risk/var/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'confidence_level': confidenceLevel,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw RiskDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return VarResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  Future<MonteCarloResult> runMonteCarlo({
    required double initialPrice,
    required double expectedReturn,
    required double volatility,
    double timeHorizonYears = 1.0,
    int numSimulations = 10000,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/risk/monte-carlo',
      data: {
        'initial_price': initialPrice,
        'expected_return': expectedReturn,
        'volatility': volatility,
        'time_horizon_years': timeHorizonYears,
        'num_simulations': numSimulations,
      },
    );
    return MonteCarloResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /risk/monte-carlo/historical (SUDAH ADA di backend sejak
  /// sebelum milestone ini -- gap-nya murni di sisi Flutter) -- SAMA
  /// PERSIS dengan runMonteCarlo() di atas, kecuali
  /// initialPrice/expectedReturn/volatility diganti
  /// `symbol`/`startDate`/`endDate` (parameter GBM DITURUNKAN backend
  /// dari data historis riil lewat RunMonteCarloFromHistoricalDataUseCase,
  /// BUKAN dihitung ulang di Flutter). Melempar
  /// [RiskDataUnavailableException] kalau backend mengembalikan status
  /// UNAVAILABLE.
  Future<MonteCarloHistoricalResult> runMonteCarloFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double timeHorizonYears = 1.0,
    int numSimulations = 10000,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/risk/monte-carlo/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'time_horizon_years': timeHorizonYears,
        'num_simulations': numSimulations,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw RiskDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return MonteCarloHistoricalResult.fromJson(body);
  }

  Future<List<StressTestResult>> runStressTest(double portfolioValue) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/risk/stress-test',
      queryParameters: {'portfolio_value': portfolioValue},
    );
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => StressTestResult.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  /// POST /risk/stress-test/historical (Milestone 15) -- SAMA PERSIS
  /// runStressTest() di atas, kecuali `portfolioValue` diganti
  /// `symbol`/`startDate`/`endDate`/`shares` (portfolio_value
  /// DITURUNKAN backend dari harga penutupan riil PALING BARU --
  /// `shares * last_close` -- BUKAN dikarang/dihitung ulang di
  /// Flutter). Melempar [RiskDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<StressTestHistoricalResult> runStressTestFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required double shares,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/risk/stress-test/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'shares': shares,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw RiskDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    final results = (body['result'] as List<dynamic>)
        .map((json) => StressTestResult.fromJson(json as Map<String, dynamic>))
        .toList();
    return StressTestHistoricalResult(
      results: results,
      lastClose: (body['last_close'] as num).toDouble(),
      portfolioValue: (body['portfolio_value'] as num).toDouble(),
    );
  }
}

import 'dart:math';

import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/backtest_result.dart';

/// Dilempar oleh [BacktestingRepository.runBacktestFromHistoricalData]
/// kalau backend mengembalikan status UNAVAILABLE (bukan error HTTP)
/// -- mis. Massive rate limit/auth/network, symbol tidak valid, atau
/// observasi historis tidak cukup. `reason` adalah pesan APA ADANYA
/// dari backend, TIDAK PERNAH dikarang di sini.
class BacktestDataUnavailableException implements Exception {
  final String reason;
  const BacktestDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class BacktestingRepository {
  final Dio _dio;

  BacktestingRepository(this._dio);

  Future<BacktestResult> runBacktest({
    required List<double> prices,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/backtest/run',
      data: {
        'prices': prices,
        'short_window': shortWindow,
        'long_window': longWindow,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'spread_cost_pct': spreadCostPct,
        'fixed_fee': fixedFee,
      },
    );
    return BacktestResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /backtest/run/historical -- SAMA PERSIS dengan runBacktest()
  /// di atas, kecuali `prices` diganti `symbol`/`startDate`/`endDate`
  /// (harga diresolusi backend lewat Historical Market Data infra yang
  /// SUDAH ADA, BUKAN data sintetis). Melempar
  /// [BacktestDataUnavailableException] kalau backend mengembalikan
  /// status UNAVAILABLE -- TIDAK PERNAH menampilkan angka yang dikarang.
  Future<BacktestResult> runBacktestFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
    bool includeTrades = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/backtest/run/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'short_window': shortWindow,
        'long_window': longWindow,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'spread_cost_pct': spreadCostPct,
        'fixed_fee': fixedFee,
        'include_trades': includeTrades,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw BacktestDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return BacktestResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  /// Menghasilkan data harga sintetis untuk demo, menggunakan random walk
  /// dengan drift (trend) -- memudahkan user mencoba fitur tanpa perlu
  /// input data historis manual satu-satu.
  List<double> generateSyntheticPrices({
    int numDays = 250,
    double startPrice = 100,
    double annualDrift = 0.08,
    double annualVolatility = 0.2,
  }) {
    final random = Random();
    final dailyDrift = annualDrift / 252;
    final dailyVol = annualVolatility / sqrt(252);

    final prices = <double>[startPrice];
    for (int i = 1; i < numDays; i++) {
      final shock = _generateNormalRandom(random);
      final dailyReturn = dailyDrift + dailyVol * shock;
      prices.add(prices.last * (1 + dailyReturn));
    }
    return prices;
  }

  double _generateNormalRandom(Random random) {
    // Box-Muller transform untuk generate random normal dari uniform random.
    final u1 = random.nextDouble();
    final u2 = random.nextDouble();
    return sqrt(-2 * log(u1)) * cos(2 * pi * u2);
  }
}

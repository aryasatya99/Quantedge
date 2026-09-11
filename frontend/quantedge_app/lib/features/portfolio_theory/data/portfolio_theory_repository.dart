import 'dart:math';

import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/black_litterman_result.dart';
import '../domain/capm_result.dart';
import '../domain/factor_regression_result.dart';
import '../domain/fama_french_five_result.dart';
import '../domain/fama_french_result.dart';
import '../domain/frontier_point.dart';
import '../domain/optimized_portfolio.dart';
import '../domain/portfolio_metrics_result.dart';
import '../domain/rebalancing_result.dart';

/// Dilempar oleh [PortfolioTheoryRepository.analyzeCapmFromHistoricalData]
/// kalau backend mengembalikan status UNAVAILABLE (bukan error HTTP)
/// -- mis. Massive rate limit/auth/network, symbol tidak valid, atau
/// observasi overlap yang tidak cukup. `reason` adalah pesan APA
/// ADANYA dari backend, TIDAK PERNAH dikarang di sini.
class PortfolioTheoryDataUnavailableException implements Exception {
  final String reason;
  const PortfolioTheoryDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class PortfolioTheoryRepository {
  final Dio _dio;

  PortfolioTheoryRepository(this._dio);

  Future<CapmResult> analyzeCapm({
    required List<double> assetReturns,
    required List<double> marketReturns,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/capm',
      data: {
        'asset_returns': assetReturns,
        'market_returns': marketReturns,
        'risk_free_rate': riskFreeRate,
      },
    );
    return CapmResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/capm/historical (SUDAH ADA di backend
  /// sejak sebelum milestone ini -- gap-nya murni di sisi Flutter) --
  /// SAMA PERSIS dengan analyzeCapm() di atas, kecuali
  /// `assetReturns`/`marketReturns` diganti `assetSymbol`/
  /// `marketSymbol`/`startDate`/`endDate` (return diresolusi backend
  /// lewat GetReturnSeriesUseCase yang SUDAH ADA, BUKAN dihitung ulang
  /// di Flutter). Melempar [PortfolioTheoryDataUnavailableException]
  /// kalau backend mengembalikan status UNAVAILABLE.
  Future<CapmResult> analyzeCapmFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/capm/historical',
      data: {
        'asset_symbol': assetSymbol,
        'market_symbol': marketSymbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'risk_free_rate': riskFreeRate,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return CapmResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  Future<OptimizedPortfolio> optimizePortfolio({
    required List<List<double>> returnsMatrix,
    required String optimizationType,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/optimize',
      data: {
        'returns_matrix': returnsMatrix,
        'optimization_type': optimizationType,
        'risk_free_rate': riskFreeRate,
      },
    );
    return OptimizedPortfolio.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/optimize/historical -- SAMA PERSIS dengan
  /// optimizePortfolio() di atas, kecuali `returnsMatrix` diganti
  /// `symbols` (N-symbol, >=2) + `startDate`/`endDate` (return
  /// N-symbol diresolusi backend lewat Historical Market Data infra
  /// yang SUDAH ADA, BUKAN dihitung ulang di Flutter). Melempar
  /// [PortfolioTheoryDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<OptimizedPortfolio> optimizePortfolioFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required String optimizationType,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/optimize/historical',
      data: {
        'symbols': symbols,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'optimization_type': optimizationType,
        'risk_free_rate': riskFreeRate,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return OptimizedPortfolio.fromJson(body['result'] as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/black-litterman (Milestone 18) --
  /// menghitung equilibrium & posterior returns Black-Litterman lalu
  /// mengoptimalkan portfolio terhadapnya. TIDAK ADA sumber market-cap
  /// riil di aplikasi ini -- `equilibriumWeights` HARUS disuplai
  /// caller (long-only, sum=1).
  Future<BlackLittermanResult> runBlackLitterman({
    required List<String> symbols,
    required List<List<double>> returnsMatrix,
    required List<double> equilibriumWeights,
    List<BlackLittermanView> views = const [],
    double riskAversion = 2.5,
    double tau = 0.05,
    String optimizationType = 'max_sharpe',
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/black-litterman',
      data: {
        'symbols': symbols,
        'returns_matrix': returnsMatrix,
        'equilibrium_weights': equilibriumWeights,
        'views': views.map((v) => v.toJson()).toList(),
        'risk_aversion': riskAversion,
        'tau': tau,
        'optimization_type': optimizationType,
        'risk_free_rate': riskFreeRate,
      },
    );
    return BlackLittermanResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/black-litterman/historical -- SAMA PERSIS
  /// runBlackLitterman() di atas, kecuali `returnsMatrix` diganti
  /// `startDate`/`endDate` (return N-symbol diresolusi backend lewat
  /// Historical Market Data infra yang SUDAH ADA). Melempar
  /// [PortfolioTheoryDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<BlackLittermanResult> runBlackLittermanFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> equilibriumWeights,
    List<BlackLittermanView> views = const [],
    double riskAversion = 2.5,
    double tau = 0.05,
    String optimizationType = 'max_sharpe',
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/black-litterman/historical',
      data: {
        'symbols': symbols,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'equilibrium_weights': equilibriumWeights,
        'views': views.map((v) => v.toJson()).toList(),
        'risk_aversion': riskAversion,
        'tau': tau,
        'optimization_type': optimizationType,
        'risk_free_rate': riskFreeRate,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return BlackLittermanResult.fromJson(
        body['result'] as Map<String, dynamic>);
  }

  Future<List<FrontierPoint>> getEfficientFrontier({
    required List<List<double>> returnsMatrix,
    int numPoints = 20,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/efficient-frontier',
      data: {'returns_matrix': returnsMatrix, 'num_points': numPoints},
    );
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => FrontierPoint.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  /// POST /portfolio-theory/efficient-frontier/historical -- SAMA
  /// PERSIS dengan getEfficientFrontier() di atas, symbol-based
  /// (N-symbol, >=2). Melempar [PortfolioTheoryDataUnavailableException]
  /// kalau backend mengembalikan status UNAVAILABLE.
  Future<List<FrontierPoint>> getEfficientFrontierFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    int numPoints = 20,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/efficient-frontier/historical',
      data: {
        'symbols': symbols,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'num_points': numPoints,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    final List<dynamic> points = body['result'] as List<dynamic>;
    return points
        .map((json) => FrontierPoint.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  Future<FamaFrenchResult> estimateFamaFrench({
    required List<double> assetExcessReturns,
    required List<double> marketExcessReturns,
    required List<double> smbReturns,
    required List<double> hmlReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/fama-french/estimate',
      data: {
        'asset_excess_returns': assetExcessReturns,
        'market_excess_returns': marketExcessReturns,
        'smb_returns': smbReturns,
        'hml_returns': hmlReturns,
      },
    );
    return FamaFrenchResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /fama-french/estimate/historical -- SAMA PERSIS dengan
  /// estimateFamaFrench() di atas, kecuali `assetExcessReturns`/
  /// `marketExcessReturns` diganti `assetSymbol`/`marketSymbol`/
  /// `startDate`/`endDate` (diresolusi backend lewat
  /// GetReturnSeriesUseCase yang SUDAH ADA). `smbReturns`/`hmlReturns`
  /// TETAP harus disuplai caller secara manual di KEDUA mode Demo dan
  /// Real -- tidak ada provider data faktor SMB/HML real di arsitektur
  /// ini (bukan integrasi Ken French Data Library). Melempar
  /// [PortfolioTheoryDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE (termasuk kalau SMB/HML tidak
  /// disuplai).
  Future<FamaFrenchResult> estimateFamaFrenchFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
    List<double>? smbReturns,
    List<double>? hmlReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/fama-french/estimate/historical',
      data: {
        'asset_symbol': assetSymbol,
        'market_symbol': marketSymbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'risk_free_rate': riskFreeRate,
        if (smbReturns != null) 'smb_returns': smbReturns,
        if (hmlReturns != null) 'hml_returns': hmlReturns,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return FamaFrenchResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/metrics -- mengevaluasi SATU portfolio dengan
  /// bobot yang SUDAH ditentukan caller (beda dari optimizePortfolio()
  /// yang MENCARI bobot optimal).
  Future<PortfolioMetricsResult> getPortfolioMetrics({
    required List<List<double>> returnsMatrix,
    required List<double> weights,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/metrics',
      data: {
        'returns_matrix': returnsMatrix,
        'weights': weights,
        'risk_free_rate': riskFreeRate,
      },
    );
    return PortfolioMetricsResult.fromJson(
        response.data as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/metrics/historical -- SAMA PERSIS dengan
  /// getPortfolioMetrics() di atas, symbol-based (N-symbol, >=2).
  /// `weights` TETAP disuplai caller (bobot yang ingin DIEVALUASI,
  /// BUKAN dicari). Melempar [PortfolioTheoryDataUnavailableException]
  /// kalau backend mengembalikan status UNAVAILABLE.
  Future<PortfolioMetricsResult> getPortfolioMetricsFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> weights,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/metrics/historical',
      data: {
        'symbols': symbols,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'weights': weights,
        'risk_free_rate': riskFreeRate,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return PortfolioMetricsResult.fromJson(
        body['result'] as Map<String, dynamic>);
  }

  /// POST /portfolio-theory/factor-model -- regresi Generic Multi-Factor
  /// Model (R = alpha + F*beta + epsilon) via OLS. `factorReturns` bebas
  /// ditentukan caller (bukan whitelist).
  Future<FactorRegressionResult> analyzeFactorModel({
    required List<double> assetReturns,
    required Map<String, List<double>> factorReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/factor-model',
      data: {
        'asset_returns': assetReturns,
        'factor_returns': factorReturns,
      },
    );
    return FactorRegressionResult.fromJson(
        response.data as Map<String, dynamic>);
  }

  /// POST /fama-french/five-factor/estimate -- MKT-RF/SMB/HML/RMW/CMA.
  /// RMW/CMA HARUS disuplai caller, aplikasi ini tidak punya sumber data
  /// RMW/CMA historis otomatis.
  Future<FamaFrenchFiveResult> estimateFamaFrenchFive({
    required List<double> assetExcessReturns,
    required List<double> marketExcessReturns,
    required List<double> smbReturns,
    required List<double> hmlReturns,
    required List<double> rmwReturns,
    required List<double> cmaReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/fama-french/five-factor/estimate',
      data: {
        'asset_excess_returns': assetExcessReturns,
        'market_excess_returns': marketExcessReturns,
        'smb_returns': smbReturns,
        'hml_returns': hmlReturns,
        'rmw_returns': rmwReturns,
        'cma_returns': cmaReturns,
      },
    );
    return FamaFrenchFiveResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /fama-french/five-factor/estimate/historical -- SAMA PERSIS
  /// dengan estimateFamaFrenchFive() di atas, asset/market symbol-based.
  /// `smbReturns`/`hmlReturns`/`rmwReturns`/`cmaReturns` TETAP harus
  /// disuplai caller secara manual di KEDUA mode Demo dan Real -- tidak
  /// ada provider data faktor SMB/HML/RMW/CMA real di arsitektur ini.
  /// Melempar [PortfolioTheoryDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE (termasuk kalau salah satu faktor
  /// tidak disuplai).
  Future<FamaFrenchFiveResult> estimateFamaFrenchFiveFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
    List<double>? smbReturns,
    List<double>? hmlReturns,
    List<double>? rmwReturns,
    List<double>? cmaReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/fama-french/five-factor/estimate/historical',
      data: {
        'asset_symbol': assetSymbol,
        'market_symbol': marketSymbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'risk_free_rate': riskFreeRate,
        if (smbReturns != null) 'smb_returns': smbReturns,
        if (hmlReturns != null) 'hml_returns': hmlReturns,
        if (rmwReturns != null) 'rmw_returns': rmwReturns,
        if (cmaReturns != null) 'cma_returns': cmaReturns,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return FamaFrenchFiveResult.fromJson(
        body['result'] as Map<String, dynamic>);
  }

  Map<String, dynamic> generateSyntheticMarketData({int numDays = 300}) {
    final random = Random(42);

    List<double> generateReturns(double mean, double std) {
      final returns = <double>[];
      for (int i = 0; i < numDays; i++) {
        final shock = _generateNormalRandom(random);
        returns.add(mean + std * shock);
      }
      return returns;
    }

    final market = generateReturns(0.0004, 0.01);
    final assetA = generateReturns(0.0003, 0.008);
    final assetB = generateReturns(0.0006, 0.015);
    final assetC = generateReturns(0.001, 0.025);
    final smb = generateReturns(0.0001, 0.005);
    final hml = generateReturns(0.0001, 0.006);
    final rmw = generateReturns(0.0001, 0.004);
    final cma = generateReturns(0.0001, 0.004);

    return {
      'market': market,
      'assetA': assetA,
      'assetB': assetB,
      'assetC': assetC,
      'smb': smb,
      'hml': hml,
      'rmw': rmw,
      'cma': cma,
      'returnsMatrix': List.generate(
        numDays,
        (i) => [assetA[i], assetB[i], assetC[i]],
      ),
    };
  }

  double _generateNormalRandom(Random random) {
    final u1 = random.nextDouble();
    final u2 = random.nextDouble();
    return sqrt(-2 * log(u1)) * cos(2 * pi * u2);
  }

  /// POST /portfolio-theory/rebalance/historical (Milestone 20) --
  /// mensimulasikan bagaimana portfolio N-symbol berevolusi kalau
  /// bobotnya dijaga dekat `targetWeights` lewat rebalancing PERIODIC
  /// (monthly/quarterly/yearly) atau THRESHOLD (deviasi bobot >
  /// threshold). TIDAK ADA mode demo/sintetis -- rebalancing periodik
  /// butuh tanggal kalender riil, jadi HANYA didukung lewat Historical
  /// Market Data infra yang SUDAH ADA (SAMA prinsip endpoint historical
  /// lain). Biaya transaksi REUSE PERSIS konvensi Milestone 19. Melempar
  /// [PortfolioTheoryDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<RebalancingResult> runPortfolioRebalancingFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> targetWeights,
    required String mode,
    String? frequency,
    double? threshold,
    List<double>? initialWeights,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio-theory/rebalance/historical',
      data: {
        'symbols': symbols,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'target_weights': targetWeights,
        'mode': mode,
        if (frequency != null) 'frequency': frequency,
        if (threshold != null) 'threshold': threshold,
        if (initialWeights != null) 'initial_weights': initialWeights,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'spread_cost_pct': spreadCostPct,
        'fixed_fee': fixedFee,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw PortfolioTheoryDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return RebalancingResult.fromJson(body['result'] as Map<String, dynamic>);
  }
}

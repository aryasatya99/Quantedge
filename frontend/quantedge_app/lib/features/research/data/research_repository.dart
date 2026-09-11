import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/research_result.dart';

/// Dilempar oleh [ResearchRepository.analyzeFromHistoricalData] kalau
/// backend mengembalikan status UNAVAILABLE (bukan error HTTP) --
/// mis. Massive rate limit/auth/network, symbol tidak valid, atau
/// observasi historis tidak cukup. `reason` adalah pesan APA ADANYA
/// dari backend, TIDAK PERNAH dikarang di sini.
class ResearchDataUnavailableException implements Exception {
  final String reason;
  const ResearchDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class ResearchRepository {
  final Dio _dio;

  ResearchRepository(this._dio);

  /// `factorReturns`/`mlFeatures` opsional -- backend (POST
  /// /research/analyze) HANYA menghitung factor/ML section kalau
  /// parameter itu disuplai (lihat GenerateResearchAnalysisUseCase).
  /// Tanpa keduanya, hasil tetap AVAILABLE untuk backtest + risk saja
  /// -- TIDAK PERNAH dikarang untuk section yang tidak diminta.
  Future<ResearchAnalysisResult> analyze({
    required List<double> prices,
    required int shortWindow,
    required int longWindow,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
    bool includeRisk = true,
    double varConfidenceLevel = 0.95,
    Map<String, List<double>>? factorReturns,
    List<List<double>>? mlFeatures,
    int mlTrainingWindow = 252,
    int mlPredictionHorizon = 1,
    int mlRetrainEvery = 20,
    int? mlMinTrainingObservations,
    String mlWindowMode = 'rolling',
    double mlThreshold = 0.0,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/research/analyze',
      data: {
        'prices': prices,
        'short_window': shortWindow,
        'long_window': longWindow,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
        'include_risk': includeRisk,
        'var_confidence_level': varConfidenceLevel,
        if (factorReturns != null) 'factor_returns': factorReturns,
        if (mlFeatures != null) ...{
          'ml_features': mlFeatures,
          'ml_training_window': mlTrainingWindow,
          'ml_prediction_horizon': mlPredictionHorizon,
          'ml_retrain_every': mlRetrainEvery,
          if (mlMinTrainingObservations != null)
            'ml_min_training_observations': mlMinTrainingObservations,
          'ml_window_mode': mlWindowMode,
          'ml_threshold': mlThreshold,
        },
      },
    );
    return ResearchAnalysisResult.fromJson(
        response.data as Map<String, dynamic>);
  }

  /// POST /research/analyze/historical -- SAMA PERSIS dengan analyze()
  /// di atas, kecuali `prices` diganti `symbol`/`startDate`/`endDate`
  /// (harga diresolusi backend lewat Historical Market Data infra yang
  /// SUDAH ADA, BUKAN data sintetis). Melempar
  /// [ResearchDataUnavailableException] kalau backend mengembalikan
  /// status UNAVAILABLE (mis. observasi historis tidak cukup) --
  /// TIDAK PERNAH menampilkan angka yang dikarang.
  Future<ResearchAnalysisResult> analyzeFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
    bool includeRisk = true,
    double varConfidenceLevel = 0.95,
    String? benchmarkSymbol,
    double riskFreeRate = 0.02,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/research/analyze/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'short_window': shortWindow,
        'long_window': longWindow,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
        'include_risk': includeRisk,
        'var_confidence_level': varConfidenceLevel,
        if (benchmarkSymbol != null) 'benchmark_symbol': benchmarkSymbol,
        'risk_free_rate': riskFreeRate,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw ResearchDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    final result =
        ResearchAnalysisResult.fromJson(body['result'] as Map<String, dynamic>);
    return ResearchAnalysisResult(
      backtest: result.backtest,
      risk: result.risk,
      benchmark: result.benchmark,
      factor: result.factor,
      mlComparison: result.mlComparison,
      insights: result.insights,
      benchmarkUnavailableReason: body['benchmark_reason'] as String?,
    );
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }
}

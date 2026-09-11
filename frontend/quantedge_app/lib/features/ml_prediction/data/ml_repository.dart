import 'dart:math';

import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/ml_comparison_result.dart';
import '../domain/prediction_result.dart';
import '../domain/return_prediction_result.dart';
import '../domain/walk_forward_result.dart';

/// Dilempar oleh [MlRepository.predictReturnFromHistoricalData] kalau
/// backend mengembalikan status UNAVAILABLE (bukan error HTTP) -- mis.
/// Massive rate limit/auth/network, symbol tidak valid, atau observasi
/// historis tidak cukup (setelah warm-up fitur & horizon target).
/// `reason` adalah pesan APA ADANYA dari backend, TIDAK PERNAH
/// dikarang di sini.
class MlDataUnavailableException implements Exception {
  final String reason;
  const MlDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class MlRepository {
  final Dio _dio;

  MlRepository(this._dio);

  Future<PredictionResult> predictDirection({
    required List<double> prices,
    double testSizeRatio = 0.2,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/predict-direction',
      data: {'prices': prices, 'test_size_ratio': testSizeRatio},
    );
    return PredictionResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction -- regresi return kontinu (XGBRegressor,
  /// chronological split), BEDA dari predictDirection() (klasifikasi
  /// arah). `features`/`targetReturns` disuplai LANGSUNG oleh caller,
  /// TIDAK ADA feature engineering di backend maupun di sini.
  Future<ReturnPredictionResult> predictReturn({
    required List<List<double>> features,
    required List<double> targetReturns,
    double testSizeRatio = 0.2,
    List<String>? featureNames,
    String modelType = 'xgboost',
    bool tuneHyperparameters = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction',
      data: {
        'features': features,
        'target_returns': targetReturns,
        'test_size_ratio': testSizeRatio,
        if (featureNames != null) 'feature_names': featureNames,
        'model_type': modelType,
        'tune_hyperparameters': tuneHyperparameters,
      },
    );
    return ReturnPredictionResult.fromJson(
        response.data as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction/historical -- SAMA PERSIS dengan
  /// predictReturn() di atas, kecuali `features`/`targetReturns`
  /// diganti `symbol`/`startDate`/`endDate` (fitur & target dibangun
  /// backend dari harga historis riil lewat SignalFeatureEngineeringService
  /// yang SUDAH ADA -- BUKAN data sintetis, TIDAK dihitung ulang di
  /// Flutter). Melempar [MlDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<ReturnPredictionResult> predictReturnFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int predictionHorizon = 1,
    double testSizeRatio = 0.2,
    String modelType = 'xgboost',
    bool tuneHyperparameters = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'prediction_horizon': predictionHorizon,
        'test_size_ratio': testSizeRatio,
        'model_type': modelType,
        'tune_hyperparameters': tuneHyperparameters,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw MlDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return ReturnPredictionResult.fromJson(
        body['result'] as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction/model-comparison -- Milestone 13:
  /// membandingkan BEBERAPA algoritma (xgboost vs random_forest) pada
  /// features (X)/targetReturns (y)/split yang IDENTIK -- BEDA dari
  /// compareMlStrategyToBaseline (strategy backtest P&L comparison,
  /// tidak diubah/diduplikasi di sini).
  Future<List<ReturnPredictionResult>> compareReturnPredictionModels({
    required List<List<double>> features,
    required List<double> targetReturns,
    double testSizeRatio = 0.2,
    List<String>? featureNames,
    List<String> modelTypes = const ['xgboost', 'random_forest'],
    bool tuneHyperparameters = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/model-comparison',
      data: {
        'features': features,
        'target_returns': targetReturns,
        'test_size_ratio': testSizeRatio,
        if (featureNames != null) 'feature_names': featureNames,
        'model_types': modelTypes,
        'tune_hyperparameters': tuneHyperparameters,
      },
    );
    final results =
        (response.data as Map<String, dynamic>)['results'] as List<dynamic>;
    return results
        .map((r) => ReturnPredictionResult.fromJson(r as Map<String, dynamic>))
        .toList();
  }

  /// POST /ml/return-prediction/model-comparison/historical -- SAMA
  /// PERSIS compareReturnPredictionModels() di atas, symbol-based.
  /// Melempar [MlDataUnavailableException] kalau backend mengembalikan
  /// status UNAVAILABLE.
  Future<List<ReturnPredictionResult>>
      compareReturnPredictionModelsFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int predictionHorizon = 1,
    double testSizeRatio = 0.2,
    List<String> modelTypes = const ['xgboost', 'random_forest'],
    bool tuneHyperparameters = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/model-comparison/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'prediction_horizon': predictionHorizon,
        'test_size_ratio': testSizeRatio,
        'model_types': modelTypes,
        'tune_hyperparameters': tuneHyperparameters,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw MlDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    final results =
        (body['result'] as Map<String, dynamic>)['results'] as List<dynamic>;
    return results
        .map((r) => ReturnPredictionResult.fromJson(r as Map<String, dynamic>))
        .toList();
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  /// POST /ml/return-prediction/walk-forward -- retraining periodik +
  /// prediksi out-of-sample, sinyal yang dihasilkan mengalir lewat
  /// BacktestingService backend yang sudah ada (TIDAK dihitung ulang
  /// di Flutter).
  Future<WalkForwardResult> runWalkForward({
    required List<List<double>> features,
    required List<double> prices,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/walk-forward',
      data: {
        'features': features,
        'prices': prices,
        'training_window': trainingWindow,
        'prediction_horizon': predictionHorizon,
        'retrain_every': retrainEvery,
        if (minTrainingObservations != null)
          'min_training_observations': minTrainingObservations,
        'window_mode': windowMode,
        'threshold': threshold,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
      },
    );
    return WalkForwardResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction/walk-forward/historical -- SAMA PERSIS
  /// dengan runWalkForward() di atas, kecuali `features`/`prices`
  /// diganti `symbol`/`startDate`/`endDate` (fitur & harga dibangun
  /// backend dari harga historis riil lewat SignalFeatureEngineeringService
  /// yang SUDAH ADA -- BUKAN data sintetis, TIDAK dihitung ulang di
  /// Flutter). Melempar [MlDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<WalkForwardResult> runWalkForwardFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/walk-forward/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'training_window': trainingWindow,
        'prediction_horizon': predictionHorizon,
        'retrain_every': retrainEvery,
        if (minTrainingObservations != null)
          'min_training_observations': minTrainingObservations,
        'window_mode': windowMode,
        'threshold': threshold,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw MlDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return WalkForwardResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction/compare -- ML walk-forward strategy vs
  /// baseline Buy & Hold, dievaluasi pada periode/biaya yang SAMA
  /// PERSIS (lihat StrategyComparisonService backend). TIDAK ADA
  /// "skor" tambahan yang dikarang di sini.
  Future<MlComparisonResult> compareToBaseline({
    required List<List<double>> features,
    required List<double> prices,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/compare',
      data: {
        'features': features,
        'prices': prices,
        'training_window': trainingWindow,
        'prediction_horizon': predictionHorizon,
        'retrain_every': retrainEvery,
        if (minTrainingObservations != null)
          'min_training_observations': minTrainingObservations,
        'window_mode': windowMode,
        'threshold': threshold,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
      },
    );
    return MlComparisonResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /ml/return-prediction/compare/historical -- SAMA PERSIS
  /// dengan compareToBaseline() di atas, kecuali `features`/`prices`
  /// diganti `symbol`/`startDate`/`endDate` (SATU resolusi historis
  /// dipakai KEDUA sisi -- ML & Buy & Hold -- menjamin perbandingan
  /// yang adil). Melempar [MlDataUnavailableException] kalau backend
  /// mengembalikan status UNAVAILABLE.
  Future<MlComparisonResult> compareToBaselineFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/ml/return-prediction/compare/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
        'training_window': trainingWindow,
        'prediction_horizon': predictionHorizon,
        'retrain_every': retrainEvery,
        if (minTrainingObservations != null)
          'min_training_observations': minTrainingObservations,
        'window_mode': windowMode,
        'threshold': threshold,
        'initial_capital': initialCapital,
        'transaction_cost_pct': transactionCostPct,
        'slippage_pct': slippagePct,
        'include_trades': includeTrades,
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw MlDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return MlComparisonResult.fromJson(body['result'] as Map<String, dynamic>);
  }

  /// Data DEMO/SINTETIS (random walk harga + fitur [return_1d, index])
  /// -- SENGAJA sederhana & jelas berlabel demo, BUKAN data pasar riil
  /// (aplikasi ini tidak punya picker symbol historis untuk endpoint
  /// raw-array ini). Dipakai bersama oleh Return Prediction, Walk-Forward,
  /// dan Comparison tab.
  ({List<List<double>> features, List<double> prices})
      generateSyntheticFeaturesAndPrices({
    int numDays = 300,
  }) {
    final prices = generateSyntheticPrices(numDays: numDays);
    final features = List.generate(
      numDays,
      (i) => [prices[i == 0 ? 0 : i - 1], i.toDouble()],
    );
    return (features: features, prices: prices);
  }

  List<double> generateSyntheticPrices({int numDays = 500}) {
    final random = Random();
    final trend = List.generate(numDays, (i) => 100 + (i * 50 / numDays));
    final prices = <double>[];
    for (int i = 0; i < numDays; i++) {
      final noise = _generateNormalRandom(random) * 1.5;
      prices.add(trend[i] + noise);
    }
    return prices;
  }

  double _generateNormalRandom(Random random) {
    final u1 = random.nextDouble();
    final u2 = random.nextDouble();
    return sqrt(-2 * log(u1)) * cos(2 * pi * u2);
  }

  /// Menurunkan target return (period-over-period, panjang n-1) dari
  /// deret harga -- dipakai untuk demo POST /ml/return-prediction
  /// (yang butuh target_returns langsung, bukan harga).
  List<double> deriveReturnsFromPrices(List<double> prices) {
    final returns = <double>[];
    for (int i = 1; i < prices.length; i++) {
      returns.add(prices[i] / prices[i - 1] - 1);
    }
    return returns;
  }
}

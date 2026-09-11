/// Domain Model: Return Prediction (regression)
///
/// Cerminan langsung dari backend PredictReturnResponseSchema
/// (POST /ml/return-prediction) -- BEDA dari PredictionResult
/// (klasifikasi arah harga). MSE/RMSE/MAE/R² SEPENUHNYA dihitung
/// backend, TIDAK dihitung ulang di Flutter.
library;

class ReturnPredictionResult {
  final List<double> predictions;
  final List<double> actualReturns;
  final double mse;
  final double rmse;
  final double mae;
  final double rSquared;
  final int trainSize;
  final int testSize;
  final List<String>? featureNames;
  final String modelType;
  final Map<String, double>? featureImportance;
  final Map<String, dynamic>? bestHyperparameters;

  const ReturnPredictionResult({
    required this.predictions,
    required this.actualReturns,
    required this.mse,
    required this.rmse,
    required this.mae,
    required this.rSquared,
    required this.trainSize,
    required this.testSize,
    required this.featureNames,
    this.modelType = 'xgboost',
    this.featureImportance,
    this.bestHyperparameters,
  });

  factory ReturnPredictionResult.fromJson(Map<String, dynamic> json) {
    return ReturnPredictionResult(
      predictions: (json['predictions'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      actualReturns: (json['actual_returns'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      mse: (json['mse'] as num).toDouble(),
      rmse: (json['rmse'] as num).toDouble(),
      mae: (json['mae'] as num).toDouble(),
      rSquared: (json['r_squared'] as num).toDouble(),
      trainSize: json['train_size'] as int,
      testSize: json['test_size'] as int,
      featureNames: (json['feature_names'] as List<dynamic>?)
          ?.map((e) => e as String)
          .toList(),
      modelType: json['model_type'] as String? ?? 'xgboost',
      featureImportance: (json['feature_importance'] as Map<String, dynamic>?)
          ?.map((key, value) => MapEntry(key, (value as num).toDouble())),
      bestHyperparameters:
          json['best_hyperparameters'] as Map<String, dynamic>?,
    );
  }
}

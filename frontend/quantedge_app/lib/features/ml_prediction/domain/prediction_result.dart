class PredictionResult {
  final double accuracy;
  final double precision;
  final double recall;
  final double baselineAccuracy;
  final Map<String, double> featureImportance;
  final int trainSize;
  final int testSize;
  final int latestPrediction;
  final double latestPredictionProbability;

  const PredictionResult({
    required this.accuracy,
    required this.precision,
    required this.recall,
    required this.baselineAccuracy,
    required this.featureImportance,
    required this.trainSize,
    required this.testSize,
    required this.latestPrediction,
    required this.latestPredictionProbability,
  });

  factory PredictionResult.fromJson(Map<String, dynamic> json) {
    final importanceMap = json['feature_importance'] as Map<String, dynamic>;
    return PredictionResult(
      accuracy: (json['accuracy'] as num).toDouble(),
      precision: (json['precision'] as num).toDouble(),
      recall: (json['recall'] as num).toDouble(),
      baselineAccuracy: (json['baseline_accuracy'] as num).toDouble(),
      featureImportance:
          importanceMap.map((k, v) => MapEntry(k, (v as num).toDouble())),
      trainSize: json['train_size'] as int,
      testSize: json['test_size'] as int,
      latestPrediction: json['latest_prediction'] as int,
      latestPredictionProbability:
          (json['latest_prediction_probability'] as num).toDouble(),
    );
  }
}

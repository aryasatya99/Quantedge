/// Domain Model: MLModelDetail
///
/// Metadata + metrik evaluasi AMAN satu model ML terlatih -- cerminan
/// langsung dari backend `MLModelDetailResponseSchema` (GET
/// /ml/models/{symbol}/{model_name}). Metrik bertipe nullable karena
/// backend bisa mengembalikan null untuk record lama yang dibuat
/// sebelum field metrik ada -- TIDAK PERNAH diubah menjadi 0 atau
/// nilai lain yang seolah-olah nyata (lihat MLModelDetailCard).
library;

class MLModelDetail {
  final String symbol;
  final String modelName;
  final String modelVersion;
  final String trainedAt;
  final double? accuracy;
  final double? precision;
  final double? recall;
  final double? f1;
  final double? rocAuc;
  final double buyThreshold;
  final double sellThreshold;

  const MLModelDetail({
    required this.symbol,
    required this.modelName,
    required this.modelVersion,
    required this.trainedAt,
    required this.accuracy,
    required this.precision,
    required this.recall,
    required this.f1,
    required this.rocAuc,
    required this.buyThreshold,
    required this.sellThreshold,
  });

  factory MLModelDetail.fromJson(Map<String, dynamic> json) {
    final metrics = json['metrics'] as Map<String, dynamic>;
    final parameters = json['parameters'] as Map<String, dynamic>;
    return MLModelDetail(
      symbol: json['symbol'] as String,
      modelName: json['model_name'] as String,
      modelVersion: json['model_version'] as String,
      trainedAt: json['trained_at'] as String,
      accuracy: (metrics['accuracy'] as num?)?.toDouble(),
      precision: (metrics['precision'] as num?)?.toDouble(),
      recall: (metrics['recall'] as num?)?.toDouble(),
      f1: (metrics['f1'] as num?)?.toDouble(),
      rocAuc: (metrics['roc_auc'] as num?)?.toDouble(),
      buyThreshold: (parameters['buy_threshold'] as num).toDouble(),
      sellThreshold: (parameters['sell_threshold'] as num).toDouble(),
    );
  }
}

/// Domain Model: MLModelSummary
///
/// Metadata AMAN satu model ML terlatih -- cerminan langsung dari
/// backend `MLModelSummaryResponseSchema` (GET /ml/models). Model
/// bersifat GLOBAL (bukan milik user), lihat backend
/// MLModelRepository/InMemoryMLModelRepository -- TIDAK ADA objek
/// model/weights di sini, hanya string/tanggal untuk ditampilkan di
/// picker Strategy Builder.
library;

class MLModelSummary {
  final String symbol;
  final String modelName;
  final String modelVersion;
  final String trainedAt;

  const MLModelSummary({
    required this.symbol,
    required this.modelName,
    required this.modelVersion,
    required this.trainedAt,
  });

  factory MLModelSummary.fromJson(Map<String, dynamic> json) {
    return MLModelSummary(
      symbol: json['symbol'] as String,
      modelName: json['model_name'] as String,
      modelVersion: json['model_version'] as String,
      trainedAt: json['trained_at'] as String,
    );
  }
}

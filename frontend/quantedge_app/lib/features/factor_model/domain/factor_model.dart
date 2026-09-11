/// Domain Model: Generic Factor Model
///
/// Cerminan langsung dari struktur backend
/// (app/domain/entities/factor_model.py). `exposure`/`contribution`
/// bertipe nullable karena backend TIDAK menyimpan deret return
/// historis apa pun -- UI wajib menampilkan status "Data unavailable"
/// dengan alasan dari backend, bukan angka yang dikarang.
library;

enum FactorStatus {
  available('AVAILABLE'),
  unavailable('UNAVAILABLE');

  final String value;
  const FactorStatus(this.value);

  static FactorStatus fromValue(String value) =>
      FactorStatus.values.firstWhere((e) => e.value == value);
}

class FactorDefinition {
  final String factorId;
  final String name;
  final String description;
  final String category;

  const FactorDefinition({
    required this.factorId,
    required this.name,
    required this.description,
    required this.category,
  });

  factory FactorDefinition.fromJson(Map<String, dynamic> json) {
    return FactorDefinition(
      factorId: json['factor_id'] as String,
      name: json['name'] as String,
      description: json['description'] as String,
      category: json['category'] as String,
    );
  }
}

class FactorExposure {
  final String factorId;
  final String name;
  final FactorStatus status;
  final double? exposure;
  final double? contribution;
  final String? reason;

  const FactorExposure({
    required this.factorId,
    required this.name,
    required this.status,
    required this.exposure,
    required this.contribution,
    required this.reason,
  });

  factory FactorExposure.fromJson(Map<String, dynamic> json) {
    return FactorExposure(
      factorId: json['factor_id'] as String,
      name: json['name'] as String,
      status: FactorStatus.fromValue(json['status'] as String),
      exposure: (json['exposure'] as num?)?.toDouble(),
      contribution: (json['contribution'] as num?)?.toDouble(),
      reason: json['reason'] as String?,
    );
  }
}

class FactorModelResult {
  final double portfolioValue;
  final List<FactorExposure> factors;
  final double totalFactorContribution;
  final String explanation;
  final String generatedAt;

  const FactorModelResult({
    required this.portfolioValue,
    required this.factors,
    required this.totalFactorContribution,
    required this.explanation,
    required this.generatedAt,
  });

  factory FactorModelResult.fromJson(Map<String, dynamic> json) {
    return FactorModelResult(
      portfolioValue: (json['portfolio_value'] as num).toDouble(),
      factors: (json['factors'] as List<dynamic>)
          .map((f) => FactorExposure.fromJson(f as Map<String, dynamic>))
          .toList(),
      totalFactorContribution:
          (json['total_factor_contribution'] as num).toDouble(),
      explanation: json['explanation'] as String,
      generatedAt: json['generated_at'] as String,
    );
  }
}

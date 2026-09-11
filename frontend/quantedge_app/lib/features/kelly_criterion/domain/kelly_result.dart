class KellyResult {
  final double kellyFraction;
  final double halfKellyFraction;
  final double expectedGrowthRate;

  const KellyResult({
    required this.kellyFraction,
    required this.halfKellyFraction,
    required this.expectedGrowthRate,
  });

  factory KellyResult.fromJson(Map<String, dynamic> json) {
    return KellyResult(
      kellyFraction: (json['kelly_fraction'] as num).toDouble(),
      halfKellyFraction: (json['half_kelly_fraction'] as num).toDouble(),
      expectedGrowthRate: (json['expected_growth_rate'] as num).toDouble(),
    );
  }
}

/// Hasil POST /kelly/historical -- `result` SAMA PERSIS [KellyResult]
/// (raw endpoint, mode continuous), plus expected_return/variance
/// PER-PERIODE (BUKAN diannualisasi) yang DITURUNKAN backend dari
/// data historis riil -- ditampilkan APA ADANYA, TIDAK PERNAH
/// dihitung ulang di Flutter.
class KellyHistoricalResult {
  final KellyResult result;
  final double expectedReturn;
  final double variance;

  const KellyHistoricalResult({
    required this.result,
    required this.expectedReturn,
    required this.variance,
  });

  factory KellyHistoricalResult.fromJson(Map<String, dynamic> json) {
    return KellyHistoricalResult(
      result: KellyResult.fromJson(json['result'] as Map<String, dynamic>),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      variance: (json['variance'] as num).toDouble(),
    );
  }
}

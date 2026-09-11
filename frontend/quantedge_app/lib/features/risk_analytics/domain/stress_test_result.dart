class StressTestResult {
  final String scenario;
  final double priceShockPercent;
  final double portfolioValueBefore;
  final double portfolioValueAfter;
  final double absoluteLoss;
  final double percentLoss;

  const StressTestResult({
    required this.scenario,
    required this.priceShockPercent,
    required this.portfolioValueBefore,
    required this.portfolioValueAfter,
    required this.absoluteLoss,
    required this.percentLoss,
  });

  factory StressTestResult.fromJson(Map<String, dynamic> json) {
    return StressTestResult(
      scenario: json['scenario'] as String,
      priceShockPercent: (json['price_shock_percent'] as num).toDouble(),
      portfolioValueBefore: (json['portfolio_value_before'] as num).toDouble(),
      portfolioValueAfter: (json['portfolio_value_after'] as num).toDouble(),
      absoluteLoss: (json['absolute_loss'] as num).toDouble(),
      percentLoss: (json['percent_loss'] as num).toDouble(),
    );
  }
}

/// Hasil POST /risk/stress-test/historical (Milestone 15) -- `results`
/// SAMA PERSIS [StressTestResult] (raw endpoint, skenario shock TIDAK
/// berubah), plus `portfolioValue`/`lastClose` yang DITURUNKAN backend
/// dari harga penutupan riil PALING BARU (`shares * last_close`) --
/// ditampilkan APA ADANYA, TIDAK PERNAH dihitung ulang di Flutter.
class StressTestHistoricalResult {
  final List<StressTestResult> results;
  final double lastClose;
  final double portfolioValue;

  const StressTestHistoricalResult({
    required this.results,
    required this.lastClose,
    required this.portfolioValue,
  });
}

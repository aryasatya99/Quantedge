class MonteCarloResult {
  final double meanFinalPrice;
  final double medianFinalPrice;
  final double percentile5;
  final double percentile95;
  final double var95;
  final double probabilityOfLoss;

  const MonteCarloResult({
    required this.meanFinalPrice,
    required this.medianFinalPrice,
    required this.percentile5,
    required this.percentile95,
    required this.var95,
    required this.probabilityOfLoss,
  });

  factory MonteCarloResult.fromJson(Map<String, dynamic> json) {
    return MonteCarloResult(
      meanFinalPrice: (json['mean_final_price'] as num).toDouble(),
      medianFinalPrice: (json['median_final_price'] as num).toDouble(),
      percentile5: (json['percentile_5'] as num).toDouble(),
      percentile95: (json['percentile_95'] as num).toDouble(),
      var95: (json['var_95'] as num).toDouble(),
      probabilityOfLoss: (json['probability_of_loss'] as num).toDouble(),
    );
  }
}

/// Hasil POST /risk/monte-carlo/historical -- `result` SAMA PERSIS
/// [MonteCarloResult] (raw endpoint), plus parameter GBM (initial
/// price/expected return/volatility) yang DITURUNKAN backend dari
/// data historis riil -- ditampilkan APA ADANYA, TIDAK PERNAH
/// dihitung ulang di Flutter.
class MonteCarloHistoricalResult {
  final MonteCarloResult result;
  final double initialPrice;
  final double expectedReturn;
  final double volatility;

  const MonteCarloHistoricalResult({
    required this.result,
    required this.initialPrice,
    required this.expectedReturn,
    required this.volatility,
  });

  factory MonteCarloHistoricalResult.fromJson(Map<String, dynamic> json) {
    return MonteCarloHistoricalResult(
      result: MonteCarloResult.fromJson(json['result'] as Map<String, dynamic>),
      initialPrice: (json['initial_price'] as num).toDouble(),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      volatility: (json['volatility'] as num).toDouble(),
    );
  }
}

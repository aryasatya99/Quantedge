class PortfolioMetricsResult {
  final double expectedReturn;
  final double variance;
  final double volatility;
  final double sharpeRatio;
  final List<List<double>> covarianceMatrix;
  final List<List<double>> correlationMatrix;

  const PortfolioMetricsResult({
    required this.expectedReturn,
    required this.variance,
    required this.volatility,
    required this.sharpeRatio,
    required this.covarianceMatrix,
    required this.correlationMatrix,
  });

  factory PortfolioMetricsResult.fromJson(Map<String, dynamic> json) {
    List<List<double>> toMatrix(dynamic raw) => (raw as List<dynamic>)
        .map((row) =>
            (row as List<dynamic>).map((v) => (v as num).toDouble()).toList())
        .toList();

    return PortfolioMetricsResult(
      expectedReturn: (json['expected_return'] as num).toDouble(),
      variance: (json['variance'] as num).toDouble(),
      volatility: (json['volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      covarianceMatrix: toMatrix(json['covariance_matrix']),
      correlationMatrix: toMatrix(json['correlation_matrix']),
    );
  }
}

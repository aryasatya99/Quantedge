/// `riskContributions`/`normalizedRiskContributions` (Milestone 17) HANYA
/// terisi kalau optimizationType="risk_parity" -- null untuk
/// min_variance/max_sharpe (TIDAK PERNAH dikarang/di-duplikasi dari
/// weights, lihat PortfolioOptimizationService.risk_parity_portfolio
/// backend).
class OptimizedPortfolio {
  final List<double> weights;
  final double expectedReturn;
  final double volatility;
  final double sharpeRatio;
  final List<double>? riskContributions;
  final List<double>? normalizedRiskContributions;

  const OptimizedPortfolio({
    required this.weights,
    required this.expectedReturn,
    required this.volatility,
    required this.sharpeRatio,
    this.riskContributions,
    this.normalizedRiskContributions,
  });

  factory OptimizedPortfolio.fromJson(Map<String, dynamic> json) {
    return OptimizedPortfolio(
      weights: (json['weights'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      volatility: (json['volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      riskContributions: (json['risk_contributions'] as List<dynamic>?)
          ?.map((e) => (e as num).toDouble())
          .toList(),
      normalizedRiskContributions:
          (json['normalized_risk_contributions'] as List<dynamic>?)
              ?.map((e) => (e as num).toDouble())
              .toList(),
    );
  }
}

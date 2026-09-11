class CapmResult {
  final double beta;
  final double expectedReturn;
  final double alpha;

  const CapmResult({
    required this.beta,
    required this.expectedReturn,
    required this.alpha,
  });

  factory CapmResult.fromJson(Map<String, dynamic> json) {
    return CapmResult(
      beta: (json['beta'] as num).toDouble(),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      alpha: (json['alpha'] as num).toDouble(),
    );
  }
}

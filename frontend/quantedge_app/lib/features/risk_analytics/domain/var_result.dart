class VarResult {
  final double historicalVar;
  final double parametricVar;
  final double conditionalVar;

  const VarResult({
    required this.historicalVar,
    required this.parametricVar,
    required this.conditionalVar,
  });

  factory VarResult.fromJson(Map<String, dynamic> json) {
    return VarResult(
      historicalVar: (json['historical_var'] as num).toDouble(),
      parametricVar: (json['parametric_var'] as num).toDouble(),
      conditionalVar: (json['conditional_var'] as num).toDouble(),
    );
  }
}

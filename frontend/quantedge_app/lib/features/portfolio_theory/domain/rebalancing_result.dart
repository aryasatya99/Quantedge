/// Domain Model: RebalancingResult (Milestone 20)
///
/// Cerminan langsung dari struktur backend
/// (app/domain/entities/rebalancing_result.py -- POST
/// /portfolio-theory/rebalance/historical).
class RebalanceEvent {
  final DateTime date;
  final String reason;
  final double turnover;
  final double cost;

  const RebalanceEvent({
    required this.date,
    required this.reason,
    required this.turnover,
    required this.cost,
  });

  factory RebalanceEvent.fromJson(Map<String, dynamic> json) {
    return RebalanceEvent(
      date: DateTime.parse(json['date'] as String),
      reason: json['reason'] as String,
      turnover: (json['turnover'] as num).toDouble(),
      cost: (json['cost'] as num).toDouble(),
    );
  }
}

class RebalancingResult {
  final List<double> netEquityCurve;
  final List<double> grossEquityCurve;
  final double totalReturn;
  final double grossReturn;
  final double annualizedReturn;
  final double annualizedVolatility;
  final double sharpeRatio;
  final double sortinoRatio;
  final double maxDrawdown;
  final int numRebalances;
  final double totalTurnover;
  final double totalTransactionCost;
  final List<RebalanceEvent> events;

  const RebalancingResult({
    required this.netEquityCurve,
    required this.grossEquityCurve,
    required this.totalReturn,
    required this.grossReturn,
    required this.annualizedReturn,
    required this.annualizedVolatility,
    required this.sharpeRatio,
    required this.sortinoRatio,
    required this.maxDrawdown,
    required this.numRebalances,
    required this.totalTurnover,
    required this.totalTransactionCost,
    required this.events,
  });

  factory RebalancingResult.fromJson(Map<String, dynamic> json) {
    return RebalancingResult(
      netEquityCurve: (json['net_equity_curve'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      grossEquityCurve: (json['gross_equity_curve'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      totalReturn: (json['total_return'] as num).toDouble(),
      grossReturn: (json['gross_return'] as num).toDouble(),
      annualizedReturn: (json['annualized_return'] as num).toDouble(),
      annualizedVolatility: (json['annualized_volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      sortinoRatio: (json['sortino_ratio'] as num).toDouble(),
      maxDrawdown: (json['max_drawdown'] as num).toDouble(),
      numRebalances: json['num_rebalances'] as int,
      totalTurnover: (json['total_turnover'] as num).toDouble(),
      totalTransactionCost: (json['total_transaction_cost'] as num).toDouble(),
      events: (json['events'] as List<dynamic>)
          .map((e) => RebalanceEvent.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

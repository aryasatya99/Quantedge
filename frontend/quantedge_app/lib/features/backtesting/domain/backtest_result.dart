import '../../../core/models/trade.dart';

class BacktestResult {
  final double totalReturn;
  final double annualizedReturn;
  final double annualizedVolatility;
  final double sharpeRatio;
  final double sortinoRatio;
  final double calmarRatio;
  final double maxDrawdown;
  final int maxDrawdownDuration;
  final int? recoveryDuration;
  final double recoveryFactor;
  final int numTrades;
  final double winRate;
  final List<double> equityCurve;
  // Milestone 19 -- gross_return == totalReturn & totalTransactionCost
  // == 0.0 kalau semua parameter transaction cost = 0.0 (default).
  final double grossReturn;
  final double totalTransactionCost;
  // Non-null only when the caller requested `include_trades: true` on
  // POST /backtest/run/historical -- SAME shared Trade/TradeStats model
  // used by Research/ML Walk-Forward/ML Comparison (core/models/trade.dart),
  // NOT recomputed here.
  final List<Trade>? trades;
  final TradeStats? tradeStats;

  const BacktestResult({
    required this.totalReturn,
    required this.annualizedReturn,
    required this.annualizedVolatility,
    required this.sharpeRatio,
    required this.sortinoRatio,
    required this.calmarRatio,
    required this.maxDrawdown,
    this.maxDrawdownDuration = 0,
    this.recoveryDuration,
    this.recoveryFactor = 0.0,
    required this.numTrades,
    required this.winRate,
    required this.equityCurve,
    this.grossReturn = 0.0,
    this.totalTransactionCost = 0.0,
    this.trades,
    this.tradeStats,
  });

  factory BacktestResult.fromJson(Map<String, dynamic> json) {
    return BacktestResult(
      totalReturn: (json['total_return'] as num).toDouble(),
      annualizedReturn: (json['annualized_return'] as num).toDouble(),
      annualizedVolatility: (json['annualized_volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      sortinoRatio: (json['sortino_ratio'] as num).toDouble(),
      calmarRatio: (json['calmar_ratio'] as num).toDouble(),
      maxDrawdown: (json['max_drawdown'] as num).toDouble(),
      maxDrawdownDuration: json['max_drawdown_duration'] as int? ?? 0,
      recoveryDuration: json['recovery_duration'] as int?,
      recoveryFactor: (json['recovery_factor'] as num?)?.toDouble() ?? 0.0,
      numTrades: json['num_trades'] as int,
      winRate: (json['win_rate'] as num).toDouble(),
      equityCurve: (json['equity_curve'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      grossReturn: (json['gross_return'] as num?)?.toDouble() ?? 0.0,
      totalTransactionCost:
          (json['total_transaction_cost'] as num?)?.toDouble() ?? 0.0,
      trades: tradesFromJson(json['trades']),
      tradeStats: tradeStatsFromJson(json['trade_stats']),
    );
  }
}

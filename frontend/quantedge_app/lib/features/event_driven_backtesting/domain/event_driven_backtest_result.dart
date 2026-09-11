/// Domain models for POST /api/v1/backtests (the discrete, event-driven
/// engine -- distinct from the existing return-based `BacktestResult`
/// used by the Backtesting feature).
library;

class BacktestSummary {
  final double initialCapital;
  final double finalEquity;
  final double totalReturn;
  final double cagr;
  final double annualizedVolatility;
  final double sharpeRatio;
  final double sortinoRatio;
  final double calmarRatio;
  final double maxDrawdown;
  final int maxDrawdownDurationBars;
  final int totalTrades;
  final int winningTrades;
  final int losingTrades;
  final double winRate;
  final double averageWin;
  final double averageLoss;
  final double? profitFactor;
  final double expectancy;
  final double averageHoldingPeriodBars;
  final double? benchmarkReturn;
  final double? excessReturn;

  const BacktestSummary({
    required this.initialCapital,
    required this.finalEquity,
    required this.totalReturn,
    required this.cagr,
    required this.annualizedVolatility,
    required this.sharpeRatio,
    required this.sortinoRatio,
    required this.calmarRatio,
    required this.maxDrawdown,
    required this.maxDrawdownDurationBars,
    required this.totalTrades,
    required this.winningTrades,
    required this.losingTrades,
    required this.winRate,
    required this.averageWin,
    required this.averageLoss,
    required this.profitFactor,
    required this.expectancy,
    required this.averageHoldingPeriodBars,
    required this.benchmarkReturn,
    required this.excessReturn,
  });

  factory BacktestSummary.fromJson(Map<String, dynamic> json) {
    return BacktestSummary(
      initialCapital: (json['initial_capital'] as num).toDouble(),
      finalEquity: (json['final_equity'] as num).toDouble(),
      totalReturn: (json['total_return'] as num).toDouble(),
      cagr: (json['cagr'] as num).toDouble(),
      annualizedVolatility: (json['annualized_volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      sortinoRatio: (json['sortino_ratio'] as num).toDouble(),
      calmarRatio: (json['calmar_ratio'] as num).toDouble(),
      maxDrawdown: (json['max_drawdown'] as num).toDouble(),
      maxDrawdownDurationBars: json['max_drawdown_duration_bars'] as int,
      totalTrades: json['total_trades'] as int,
      winningTrades: json['winning_trades'] as int,
      losingTrades: json['losing_trades'] as int,
      winRate: (json['win_rate'] as num).toDouble(),
      averageWin: (json['average_win'] as num).toDouble(),
      averageLoss: (json['average_loss'] as num).toDouble(),
      profitFactor: (json['profit_factor'] as num?)?.toDouble(),
      expectancy: (json['expectancy'] as num).toDouble(),
      averageHoldingPeriodBars:
          (json['average_holding_period_bars'] as num).toDouble(),
      benchmarkReturn: (json['benchmark_return'] as num?)?.toDouble(),
      excessReturn: (json['excess_return'] as num?)?.toDouble(),
    );
  }
}

class BacktestSnapshot {
  final DateTime timestamp;
  final double totalEquity;
  final double drawdown;
  final double cumulativeReturn;

  const BacktestSnapshot({
    required this.timestamp,
    required this.totalEquity,
    required this.drawdown,
    required this.cumulativeReturn,
  });

  factory BacktestSnapshot.fromJson(Map<String, dynamic> json) {
    return BacktestSnapshot(
      timestamp: DateTime.parse(json['timestamp'] as String),
      totalEquity: (json['total_equity'] as num).toDouble(),
      drawdown: (json['drawdown'] as num).toDouble(),
      cumulativeReturn: (json['cumulative_return'] as num).toDouble(),
    );
  }
}

class BacktestTrade {
  final DateTime entryTimestamp;
  final double entryPrice;
  final DateTime exitTimestamp;
  final double exitPrice;
  final double quantity;
  final double netPnl;
  final double returnPct;
  final int holdingPeriodBars;

  const BacktestTrade({
    required this.entryTimestamp,
    required this.entryPrice,
    required this.exitTimestamp,
    required this.exitPrice,
    required this.quantity,
    required this.netPnl,
    required this.returnPct,
    required this.holdingPeriodBars,
  });

  factory BacktestTrade.fromJson(Map<String, dynamic> json) {
    return BacktestTrade(
      entryTimestamp: DateTime.parse(json['entry_timestamp'] as String),
      entryPrice: (json['entry_price'] as num).toDouble(),
      exitTimestamp: DateTime.parse(json['exit_timestamp'] as String),
      exitPrice: (json['exit_price'] as num).toDouble(),
      quantity: (json['quantity'] as num).toDouble(),
      netPnl: (json['net_pnl'] as num).toDouble(),
      returnPct: (json['return_pct'] as num).toDouble(),
      holdingPeriodBars: json['holding_period_bars'] as int,
    );
  }
}

class BacktestRunResult {
  final BacktestSummary summary;
  final List<BacktestSnapshot> equityCurve;
  final List<double> drawdownCurve;
  final List<BacktestTrade> trades;

  const BacktestRunResult({
    required this.summary,
    required this.equityCurve,
    required this.drawdownCurve,
    required this.trades,
  });

  factory BacktestRunResult.fromJson(Map<String, dynamic> json) {
    return BacktestRunResult(
      summary: BacktestSummary.fromJson(json['summary'] as Map<String, dynamic>),
      equityCurve: (json['equity_curve'] as List)
          .map((e) => BacktestSnapshot.fromJson(e as Map<String, dynamic>))
          .toList(),
      drawdownCurve: (json['drawdown_curve'] as List)
          .map((e) => (e as num).toDouble())
          .toList(),
      trades: (json['trades'] as List)
          .map((e) => BacktestTrade.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

/// Thrown when the backend returns `status: UNAVAILABLE` (bad symbol,
/// vendor error, or too few historical observations) -- NOT an HTTP
/// error, matches the existing status/result/reason convention used
/// across CAPM/Fama-French/Kelly/the older backtest engine.
class BacktestUnavailableException implements Exception {
  final String reason;
  const BacktestUnavailableException(this.reason);

  @override
  String toString() => reason;
}

/// Shared Domain Model: Trade / TradeStats
///
/// Cerminan langsung dari backend TradeResponseSchema/TradeStatsResponseSchema
/// (app/presentation/schemas/backtest_schema.py) -- dipakai BERSAMA oleh
/// Research, Backtest, ML Walk-Forward, dan ML Comparison (SEMUA endpoint
/// yang mendukung `include_trades`), TIDAK diduplikasi per-fitur.
/// `entryDate`/`exitDate` null untuk flow raw-array (tidak ada tanggal),
/// terisi untuk flow historical-data -- TIDAK PERNAH dikarang di sini.
library;

class Trade {
  final int entryIndex;
  final int exitIndex;
  final String direction;
  final double returnPct;
  final int holdingPeriods;
  final bool isOpenAtEnd;
  final String? entryDate;
  final String? exitDate;

  const Trade({
    required this.entryIndex,
    required this.exitIndex,
    required this.direction,
    required this.returnPct,
    required this.holdingPeriods,
    required this.isOpenAtEnd,
    required this.entryDate,
    required this.exitDate,
  });

  factory Trade.fromJson(Map<String, dynamic> json) {
    return Trade(
      entryIndex: json['entry_index'] as int,
      exitIndex: json['exit_index'] as int,
      direction: json['direction'] as String,
      returnPct: (json['return_pct'] as num).toDouble(),
      holdingPeriods: json['holding_periods'] as int,
      isOpenAtEnd: json['is_open_at_end'] as bool,
      entryDate: json['entry_date'] as String?,
      exitDate: json['exit_date'] as String?,
    );
  }
}

class TradeStats {
  final int totalTrades;
  final int winningTrades;
  final int losingTrades;
  final double tradeWinRate;
  final double? profitFactor;
  final double expectancy;
  final double? averageWin;
  final double? averageLoss;
  final double? largestWin;
  final double? largestLoss;
  final int winningStreak;
  final int losingStreak;

  const TradeStats({
    required this.totalTrades,
    required this.winningTrades,
    required this.losingTrades,
    required this.tradeWinRate,
    required this.profitFactor,
    required this.expectancy,
    required this.averageWin,
    required this.averageLoss,
    required this.largestWin,
    required this.largestLoss,
    required this.winningStreak,
    required this.losingStreak,
  });

  factory TradeStats.fromJson(Map<String, dynamic> json) {
    return TradeStats(
      totalTrades: json['total_trades'] as int,
      winningTrades: json['winning_trades'] as int,
      losingTrades: json['losing_trades'] as int,
      tradeWinRate: (json['trade_win_rate'] as num).toDouble(),
      profitFactor: (json['profit_factor'] as num?)?.toDouble(),
      expectancy: (json['expectancy'] as num).toDouble(),
      averageWin: (json['average_win'] as num?)?.toDouble(),
      averageLoss: (json['average_loss'] as num?)?.toDouble(),
      largestWin: (json['largest_win'] as num?)?.toDouble(),
      largestLoss: (json['largest_loss'] as num?)?.toDouble(),
      winningStreak: (json['winning_streak'] as num?)?.toInt() ?? 0,
      losingStreak: (json['losing_streak'] as num?)?.toInt() ?? 0,
    );
  }
}

List<Trade>? tradesFromJson(dynamic json) {
  if (json == null) return null;
  return (json as List<dynamic>)
      .map((e) => Trade.fromJson(e as Map<String, dynamic>))
      .toList();
}

TradeStats? tradeStatsFromJson(dynamic json) {
  if (json == null) return null;
  return TradeStats.fromJson(json as Map<String, dynamic>);
}

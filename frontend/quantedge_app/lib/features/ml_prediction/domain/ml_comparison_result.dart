/// Domain Model: ML vs Buy & Hold Comparison
///
/// Cerminan langsung dari backend CompareMlStrategyToBaselineResponseSchema
/// (POST /ml/return-prediction/compare). `mlOutperformed` & seluruh
/// selisih SEPENUHNYA dihitung backend (StrategyComparisonService) --
/// TIDAK ADA "skor" atau penilaian tambahan yang dikarang di Flutter.
library;

import '../../../core/models/trade.dart';

class MlComparisonResult {
  final double mlTotalReturn;
  final double baselineTotalReturn;
  final double returnDifference;
  final double mlAnnualizedReturn;
  final double baselineAnnualizedReturn;
  final double mlVolatility;
  final double baselineVolatility;
  final double volatilityDifference;
  final double mlSharpeRatio;
  final double baselineSharpeRatio;
  final double sharpeDifference;
  final double mlMaxDrawdown;
  final double baselineMaxDrawdown;
  final double drawdownDifference;
  final int mlNumTrades;
  final int baselineNumTrades;
  final double mlWinRate;
  final double baselineWinRate;
  final bool mlOutperformed;
  final double? mlMse;
  final double? mlRmse;
  final double? mlMae;
  final double? mlRSquared;
  final List<Trade>? mlTrades;
  final TradeStats? mlTradeStats;
  final List<Trade>? baselineTrades;
  final TradeStats? baselineTradeStats;

  const MlComparisonResult({
    required this.mlTotalReturn,
    required this.baselineTotalReturn,
    required this.returnDifference,
    required this.mlAnnualizedReturn,
    required this.baselineAnnualizedReturn,
    required this.mlVolatility,
    required this.baselineVolatility,
    required this.volatilityDifference,
    required this.mlSharpeRatio,
    required this.baselineSharpeRatio,
    required this.sharpeDifference,
    required this.mlMaxDrawdown,
    required this.baselineMaxDrawdown,
    required this.drawdownDifference,
    required this.mlNumTrades,
    required this.baselineNumTrades,
    required this.mlWinRate,
    required this.baselineWinRate,
    required this.mlOutperformed,
    required this.mlMse,
    required this.mlRmse,
    required this.mlMae,
    required this.mlRSquared,
    required this.mlTrades,
    required this.mlTradeStats,
    required this.baselineTrades,
    required this.baselineTradeStats,
  });

  factory MlComparisonResult.fromJson(Map<String, dynamic> json) {
    return MlComparisonResult(
      mlTotalReturn: (json['ml_total_return'] as num).toDouble(),
      baselineTotalReturn: (json['baseline_total_return'] as num).toDouble(),
      returnDifference: (json['return_difference'] as num).toDouble(),
      mlAnnualizedReturn: (json['ml_annualized_return'] as num).toDouble(),
      baselineAnnualizedReturn:
          (json['baseline_annualized_return'] as num).toDouble(),
      mlVolatility: (json['ml_volatility'] as num).toDouble(),
      baselineVolatility: (json['baseline_volatility'] as num).toDouble(),
      volatilityDifference: (json['volatility_difference'] as num).toDouble(),
      mlSharpeRatio: (json['ml_sharpe_ratio'] as num).toDouble(),
      baselineSharpeRatio: (json['baseline_sharpe_ratio'] as num).toDouble(),
      sharpeDifference: (json['sharpe_difference'] as num).toDouble(),
      mlMaxDrawdown: (json['ml_max_drawdown'] as num).toDouble(),
      baselineMaxDrawdown: (json['baseline_max_drawdown'] as num).toDouble(),
      drawdownDifference: (json['drawdown_difference'] as num).toDouble(),
      mlNumTrades: json['ml_num_trades'] as int,
      baselineNumTrades: json['baseline_num_trades'] as int,
      mlWinRate: (json['ml_win_rate'] as num).toDouble(),
      baselineWinRate: (json['baseline_win_rate'] as num).toDouble(),
      mlOutperformed: json['ml_outperformed'] as bool,
      mlMse: (json['ml_mse'] as num?)?.toDouble(),
      mlRmse: (json['ml_rmse'] as num?)?.toDouble(),
      mlMae: (json['ml_mae'] as num?)?.toDouble(),
      mlRSquared: (json['ml_r_squared'] as num?)?.toDouble(),
      mlTrades: tradesFromJson(json['ml_trades']),
      mlTradeStats: tradeStatsFromJson(json['ml_trade_stats']),
      baselineTrades: tradesFromJson(json['baseline_trades']),
      baselineTradeStats: tradeStatsFromJson(json['baseline_trade_stats']),
    );
  }
}

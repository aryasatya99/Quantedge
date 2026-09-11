/// Domain Model: ML Return Prediction Walk-Forward
///
/// Cerminan langsung dari backend
/// RunReturnPredictionWalkForwardBacktestResponseSchema
/// (POST /ml/return-prediction/walk-forward). Trading metrics
/// (total_return, sharpe_ratio, dst) SEPENUHNYA dihitung
/// BacktestingService backend -- TIDAK dihitung ulang di Flutter.
library;

import '../../../core/models/trade.dart';

class WalkForwardResult {
  final int trainingWindow;
  final int predictionHorizon;
  final int retrainEvery;
  final String windowMode;
  final double threshold;

  final int numPredictions;
  final int numEvaluablePredictions;
  final List<double> predictedReturns;
  final List<double> actualReturns;
  final List<int> predictionIndices;
  final double? mlMse;
  final double? mlRmse;
  final double? mlMae;
  final double? mlRSquared;

  final double totalReturn;
  final double annualizedReturn;
  final double annualizedVolatility;
  final double sharpeRatio;
  final double maxDrawdown;
  final int numTrades;
  final double winRate;
  final List<double> equityCurve;

  final List<Trade>? trades;
  final TradeStats? tradeStats;

  const WalkForwardResult({
    required this.trainingWindow,
    required this.predictionHorizon,
    required this.retrainEvery,
    required this.windowMode,
    required this.threshold,
    required this.numPredictions,
    required this.numEvaluablePredictions,
    required this.predictedReturns,
    required this.actualReturns,
    required this.predictionIndices,
    required this.mlMse,
    required this.mlRmse,
    required this.mlMae,
    required this.mlRSquared,
    required this.totalReturn,
    required this.annualizedReturn,
    required this.annualizedVolatility,
    required this.sharpeRatio,
    required this.maxDrawdown,
    required this.numTrades,
    required this.winRate,
    required this.equityCurve,
    required this.trades,
    required this.tradeStats,
  });

  factory WalkForwardResult.fromJson(Map<String, dynamic> json) {
    return WalkForwardResult(
      trainingWindow: json['training_window'] as int,
      predictionHorizon: json['prediction_horizon'] as int,
      retrainEvery: json['retrain_every'] as int,
      windowMode: json['window_mode'] as String,
      threshold: (json['threshold'] as num).toDouble(),
      numPredictions: json['num_predictions'] as int,
      numEvaluablePredictions: json['num_evaluable_predictions'] as int,
      predictedReturns: (json['predicted_returns'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      actualReturns: (json['actual_returns'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      predictionIndices: (json['prediction_indices'] as List<dynamic>)
          .map((e) => e as int)
          .toList(),
      mlMse: (json['ml_mse'] as num?)?.toDouble(),
      mlRmse: (json['ml_rmse'] as num?)?.toDouble(),
      mlMae: (json['ml_mae'] as num?)?.toDouble(),
      mlRSquared: (json['ml_r_squared'] as num?)?.toDouble(),
      totalReturn: (json['total_return'] as num).toDouble(),
      annualizedReturn: (json['annualized_return'] as num).toDouble(),
      annualizedVolatility: (json['annualized_volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
      maxDrawdown: (json['max_drawdown'] as num).toDouble(),
      numTrades: json['num_trades'] as int,
      winRate: (json['win_rate'] as num).toDouble(),
      equityCurve: (json['equity_curve'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      trades: tradesFromJson(json['trades']),
      tradeStats: tradeStatsFromJson(json['trade_stats']),
    );
  }
}

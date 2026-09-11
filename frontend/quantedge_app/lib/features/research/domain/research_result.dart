/// Domain Model: Research Analysis
///
/// Cerminan langsung dari struktur backend
/// (app/application/dto/research_analysis_dto.py -- POST /research/analyze).
/// `risk`/`factor`/`mlComparison` bertipe nullable karena backend HANYA
/// mengisinya kalau diminta/disuplai inputnya -- TIDAK PERNAH dikarang
/// jadi nilai default kalau section itu tidak diminta.
library;

import '../../../core/models/trade.dart';

class ResearchBacktestSection {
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
  final double grossReturn;
  final double totalTransactionCost;
  final List<Trade>? trades;
  final TradeStats? tradeStats;

  const ResearchBacktestSection({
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

  factory ResearchBacktestSection.fromJson(Map<String, dynamic> json) {
    return ResearchBacktestSection(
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

class ResearchRiskSection {
  final double historicalVar;
  final double parametricVar;
  final double conditionalVar;

  const ResearchRiskSection({
    required this.historicalVar,
    required this.parametricVar,
    required this.conditionalVar,
  });

  factory ResearchRiskSection.fromJson(Map<String, dynamic> json) {
    return ResearchRiskSection(
      historicalVar: (json['historical_var'] as num).toDouble(),
      parametricVar: (json['parametric_var'] as num).toDouble(),
      conditionalVar: (json['conditional_var'] as num).toDouble(),
    );
  }
}

class ResearchBenchmarkSection {
  final double beta;
  final double expectedReturn;
  final double alpha;

  const ResearchBenchmarkSection({
    required this.beta,
    required this.expectedReturn,
    required this.alpha,
  });

  factory ResearchBenchmarkSection.fromJson(Map<String, dynamic> json) {
    return ResearchBenchmarkSection(
      beta: (json['beta'] as num).toDouble(),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      alpha: (json['alpha'] as num).toDouble(),
    );
  }
}

class ResearchFactorSection {
  final double alpha;
  final Map<String, double> factorLoadings;
  final double rSquared;
  final double adjustedRSquared;

  const ResearchFactorSection({
    required this.alpha,
    required this.factorLoadings,
    required this.rSquared,
    required this.adjustedRSquared,
  });

  factory ResearchFactorSection.fromJson(Map<String, dynamic> json) {
    return ResearchFactorSection(
      alpha: (json['alpha'] as num).toDouble(),
      factorLoadings: (json['factor_loadings'] as Map<String, dynamic>)
          .map((key, value) => MapEntry(key, (value as num).toDouble())),
      rSquared: (json['r_squared'] as num).toDouble(),
      adjustedRSquared: (json['adjusted_r_squared'] as num).toDouble(),
    );
  }
}

class ResearchMlComparisonSection {
  final double mlTotalReturn;
  final double baselineTotalReturn;
  final double returnDifference;
  final double mlSharpeRatio;
  final double baselineSharpeRatio;
  final double sharpeDifference;
  final double mlMaxDrawdown;
  final double baselineMaxDrawdown;
  final double drawdownDifference;
  final int mlNumTrades;
  final int baselineNumTrades;
  final bool mlOutperformed;
  final double? mlMse;
  final double? mlRmse;
  final double? mlMae;
  final double? mlRSquared;

  const ResearchMlComparisonSection({
    required this.mlTotalReturn,
    required this.baselineTotalReturn,
    required this.returnDifference,
    required this.mlSharpeRatio,
    required this.baselineSharpeRatio,
    required this.sharpeDifference,
    required this.mlMaxDrawdown,
    required this.baselineMaxDrawdown,
    required this.drawdownDifference,
    required this.mlNumTrades,
    required this.baselineNumTrades,
    required this.mlOutperformed,
    required this.mlMse,
    required this.mlRmse,
    required this.mlMae,
    required this.mlRSquared,
  });

  factory ResearchMlComparisonSection.fromJson(Map<String, dynamic> json) {
    return ResearchMlComparisonSection(
      mlTotalReturn: (json['ml_total_return'] as num).toDouble(),
      baselineTotalReturn: (json['baseline_total_return'] as num).toDouble(),
      returnDifference: (json['return_difference'] as num).toDouble(),
      mlSharpeRatio: (json['ml_sharpe_ratio'] as num).toDouble(),
      baselineSharpeRatio: (json['baseline_sharpe_ratio'] as num).toDouble(),
      sharpeDifference: (json['sharpe_difference'] as num).toDouble(),
      mlMaxDrawdown: (json['ml_max_drawdown'] as num).toDouble(),
      baselineMaxDrawdown: (json['baseline_max_drawdown'] as num).toDouble(),
      drawdownDifference: (json['drawdown_difference'] as num).toDouble(),
      mlNumTrades: json['ml_num_trades'] as int,
      baselineNumTrades: json['baseline_num_trades'] as int,
      mlOutperformed: json['ml_outperformed'] as bool,
      mlMse: (json['ml_mse'] as num?)?.toDouble(),
      mlRmse: (json['ml_rmse'] as num?)?.toDouble(),
      mlMae: (json['ml_mae'] as num?)?.toDouble(),
      mlRSquared: (json['ml_r_squared'] as num?)?.toDouble(),
    );
  }
}

class ResearchAnalysisResult {
  final ResearchBacktestSection backtest;
  final ResearchRiskSection? risk;
  final ResearchBenchmarkSection? benchmark;
  final ResearchFactorSection? factor;
  final ResearchMlComparisonSection? mlComparison;
  final List<String> insights;
  // BEDA dari section lain: field ini BUKAN bagian dari `result` JSON
  // (backend menempatkannya di level TOP, sejajar dengan `result`,
  // sebagai penjelasan MENGAPA `benchmark` di atas None meski request
  // tetap AVAILABLE) -- diisi manual oleh repository, BUKAN oleh
  // fromJson() di bawah (yang hanya mem-parse `result`).
  final String? benchmarkUnavailableReason;

  const ResearchAnalysisResult({
    required this.backtest,
    required this.risk,
    this.benchmark,
    required this.factor,
    required this.mlComparison,
    required this.insights,
    this.benchmarkUnavailableReason,
  });

  factory ResearchAnalysisResult.fromJson(Map<String, dynamic> json) {
    return ResearchAnalysisResult(
      backtest: ResearchBacktestSection.fromJson(
          json['backtest'] as Map<String, dynamic>),
      risk: json['risk'] != null
          ? ResearchRiskSection.fromJson(json['risk'] as Map<String, dynamic>)
          : null,
      benchmark: json['benchmark'] != null
          ? ResearchBenchmarkSection.fromJson(
              json['benchmark'] as Map<String, dynamic>)
          : null,
      factor: json['factor'] != null
          ? ResearchFactorSection.fromJson(
              json['factor'] as Map<String, dynamic>)
          : null,
      mlComparison: json['ml_comparison'] != null
          ? ResearchMlComparisonSection.fromJson(
              json['ml_comparison'] as Map<String, dynamic>)
          : null,
      insights:
          (json['insights'] as List<dynamic>).map((e) => e as String).toList(),
    );
  }
}

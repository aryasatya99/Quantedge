import '../../risk_analytics/domain/stress_test_result.dart';

/// Domain Entity: PortfolioReport
///
/// Merepresentasikan laporan analisis portfolio, diambil dari
/// GET /reports/portfolio. Reuse StressTestResult dari risk_analytics
/// (bukan duplikasi) karena field-nya identik dengan hasil
/// GET /risk/stress-test yang sudah ada.
///
/// `volatility`/`sharpeRatio`/`valueAtRisk95` bertipe nullable karena
/// backend belum menyimpan riwayat nilai portfolio historis --
/// UI wajib menampilkan status "tidak tersedia", bukan angka palsu.
class ReportPeriod {
  final DateTime? startDate;
  final DateTime? endDate;
  final String label;

  const ReportPeriod(
      {required this.startDate, required this.endDate, required this.label});

  factory ReportPeriod.fromJson(Map<String, dynamic> json) {
    return ReportPeriod(
      startDate: json['start_date'] != null
          ? DateTime.parse(json['start_date'] as String)
          : null,
      endDate: json['end_date'] != null
          ? DateTime.parse(json['end_date'] as String)
          : null,
      label: json['label'] as String,
    );
  }
}

class ReportSummary {
  final double portfolioValue;
  final double totalInvested;
  final double? cashBalance;
  final double unrealizedPnl;
  final double? realizedPnl;
  final double totalPnl;
  final double totalReturnPercent;
  final int numberOfHoldings;
  final bool dataComplete;

  const ReportSummary({
    required this.portfolioValue,
    required this.totalInvested,
    required this.cashBalance,
    required this.unrealizedPnl,
    required this.realizedPnl,
    required this.totalPnl,
    required this.totalReturnPercent,
    required this.numberOfHoldings,
    required this.dataComplete,
  });

  factory ReportSummary.fromJson(Map<String, dynamic> json) {
    return ReportSummary(
      portfolioValue: (json['portfolio_value'] as num).toDouble(),
      totalInvested: (json['total_invested'] as num).toDouble(),
      cashBalance: (json['cash_balance'] as num?)?.toDouble(),
      unrealizedPnl: (json['unrealized_pnl'] as num).toDouble(),
      realizedPnl: (json['realized_pnl'] as num?)?.toDouble(),
      totalPnl: (json['total_pnl'] as num).toDouble(),
      totalReturnPercent: (json['total_return_percent'] as num).toDouble(),
      numberOfHoldings: json['number_of_holdings'] as int,
      dataComplete: json['data_complete'] as bool,
    );
  }
}

class ReportPerformance {
  final double totalReturnPercent;
  final double cumulativeReturnPercent;
  final bool periodReturnAvailable;
  final String note;

  const ReportPerformance({
    required this.totalReturnPercent,
    required this.cumulativeReturnPercent,
    required this.periodReturnAvailable,
    required this.note,
  });

  factory ReportPerformance.fromJson(Map<String, dynamic> json) {
    return ReportPerformance(
      totalReturnPercent: (json['total_return_percent'] as num).toDouble(),
      cumulativeReturnPercent:
          (json['cumulative_return_percent'] as num).toDouble(),
      periodReturnAvailable: json['period_return_available'] as bool,
      note: json['note'] as String,
    );
  }
}

class ReportRisk {
  final double? volatility;
  final double? sharpeRatio;
  final double? valueAtRisk95;
  final List<StressTestResult> stressTests;
  final String unavailableNote;

  const ReportRisk({
    required this.volatility,
    required this.sharpeRatio,
    required this.valueAtRisk95,
    required this.stressTests,
    required this.unavailableNote,
  });

  factory ReportRisk.fromJson(Map<String, dynamic> json) {
    return ReportRisk(
      volatility: (json['volatility'] as num?)?.toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num?)?.toDouble(),
      valueAtRisk95: (json['value_at_risk_95'] as num?)?.toDouble(),
      stressTests: (json['stress_tests'] as List<dynamic>)
          .map((s) => StressTestResult.fromJson(s as Map<String, dynamic>))
          .toList(),
      unavailableNote: json['unavailable_note'] as String,
    );
  }
}

class ReportQuant {
  final double? beta;
  final double? alpha;
  final double? sharpeRatio;
  final bool famaFrenchAvailable;
  final double? kellyFraction;
  final String unavailableNote;

  const ReportQuant({
    required this.beta,
    required this.alpha,
    required this.sharpeRatio,
    required this.famaFrenchAvailable,
    required this.kellyFraction,
    required this.unavailableNote,
  });

  factory ReportQuant.fromJson(Map<String, dynamic> json) {
    return ReportQuant(
      beta: (json['beta'] as num?)?.toDouble(),
      alpha: (json['alpha'] as num?)?.toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num?)?.toDouble(),
      famaFrenchAvailable: json['fama_french_available'] as bool,
      kellyFraction: (json['kelly_fraction'] as num?)?.toDouble(),
      unavailableNote: json['unavailable_note'] as String,
    );
  }
}

class ReportAllocationItem {
  final String symbol;
  final double value;
  final double weightPercent;

  const ReportAllocationItem({
    required this.symbol,
    required this.value,
    required this.weightPercent,
  });

  factory ReportAllocationItem.fromJson(Map<String, dynamic> json) {
    return ReportAllocationItem(
      symbol: json['symbol'] as String,
      value: (json['value'] as num).toDouble(),
      weightPercent: (json['weight_percent'] as num).toDouble(),
    );
  }
}

class ReportHoldingItem {
  final String symbol;
  final double quantity;
  final double averageCost;
  final double? currentPrice;
  final double? marketValue;
  final double? unrealizedPnl;
  final double? weightPercent;
  final bool priceAvailable;

  const ReportHoldingItem({
    required this.symbol,
    required this.quantity,
    required this.averageCost,
    required this.currentPrice,
    required this.marketValue,
    required this.unrealizedPnl,
    required this.weightPercent,
    required this.priceAvailable,
  });

  factory ReportHoldingItem.fromJson(Map<String, dynamic> json) {
    return ReportHoldingItem(
      symbol: json['symbol'] as String,
      quantity: double.parse(json['quantity'].toString()),
      averageCost: double.parse(json['average_cost'].toString()),
      currentPrice: (json['current_price'] as num?)?.toDouble(),
      marketValue: (json['market_value'] as num?)?.toDouble(),
      unrealizedPnl: (json['unrealized_pnl'] as num?)?.toDouble(),
      weightPercent: (json['weight_percent'] as num?)?.toDouble(),
      priceAvailable: json['price_available'] as bool,
    );
  }
}

class ReportTransactionItem {
  final String date;
  final String symbol;
  final String side;
  final double quantity;
  final double price;
  final double value;

  const ReportTransactionItem({
    required this.date,
    required this.symbol,
    required this.side,
    required this.quantity,
    required this.price,
    required this.value,
  });

  factory ReportTransactionItem.fromJson(Map<String, dynamic> json) {
    return ReportTransactionItem(
      date: json['date'] as String,
      symbol: json['symbol'] as String,
      side: json['side'] as String,
      quantity: double.parse(json['quantity'].toString()),
      price: double.parse(json['price'].toString()),
      value: double.parse(json['value'].toString()),
    );
  }
}

class PortfolioReport {
  final ReportPeriod period;
  final ReportSummary summary;
  final ReportPerformance performance;
  final ReportRisk risk;
  final ReportQuant quant;
  final List<ReportAllocationItem> allocation;
  final List<ReportHoldingItem> holdings;
  final List<ReportTransactionItem> transactions;
  final DateTime generatedAt;

  const PortfolioReport({
    required this.period,
    required this.summary,
    required this.performance,
    required this.risk,
    required this.quant,
    required this.allocation,
    required this.holdings,
    required this.transactions,
    required this.generatedAt,
  });

  factory PortfolioReport.fromJson(Map<String, dynamic> json) {
    return PortfolioReport(
      period: ReportPeriod.fromJson(json['period'] as Map<String, dynamic>),
      summary: ReportSummary.fromJson(json['summary'] as Map<String, dynamic>),
      performance: ReportPerformance.fromJson(
          json['performance'] as Map<String, dynamic>),
      risk: ReportRisk.fromJson(json['risk'] as Map<String, dynamic>),
      quant: ReportQuant.fromJson(json['quant'] as Map<String, dynamic>),
      allocation: (json['allocation'] as List<dynamic>)
          .map((a) => ReportAllocationItem.fromJson(a as Map<String, dynamic>))
          .toList(),
      holdings: (json['holdings'] as List<dynamic>)
          .map((h) => ReportHoldingItem.fromJson(h as Map<String, dynamic>))
          .toList(),
      transactions: (json['transactions'] as List<dynamic>)
          .map((t) => ReportTransactionItem.fromJson(t as Map<String, dynamic>))
          .toList(),
      generatedAt: DateTime.parse(json['generated_at'] as String).toLocal(),
    );
  }
}

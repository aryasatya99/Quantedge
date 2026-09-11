import '../../backtesting/domain/backtest_result.dart';

/// Cerminan langsung dari backend AnalysisAvailability -- dipakai oleh
/// respons POST /strategies/{id}/backtest/historical. `result` null
/// jika status UNAVAILABLE (mis. belum ada vendor historical data
/// riil terpasang, atau observasi tidak cukup) -- UI WAJIB
/// membedakan status ini dari hasil sukses, TIDAK PERNAH menampilkan
/// angka performa palsu.
enum BacktestAvailability {
  available('AVAILABLE'),
  unavailable('UNAVAILABLE');

  final String value;
  const BacktestAvailability(this.value);

  static BacktestAvailability fromValue(String value) =>
      BacktestAvailability.values.firstWhere((e) => e.value == value);
}

class HistoricalBacktestResult {
  final BacktestAvailability status;
  final BacktestResult? result;
  final String? reason;
  final int observationsUsed;

  const HistoricalBacktestResult({
    required this.status,
    required this.result,
    required this.reason,
    required this.observationsUsed,
  });

  factory HistoricalBacktestResult.fromJson(Map<String, dynamic> json) {
    return HistoricalBacktestResult(
      status: BacktestAvailability.fromValue(json['status'] as String),
      result: json['result'] != null
          ? BacktestResult.fromJson(json['result'] as Map<String, dynamic>)
          : null,
      reason: json['reason'] as String?,
      observationsUsed: json['observations_used'] as int,
    );
  }
}

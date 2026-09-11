import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/kelly_result.dart';

/// Dilempar oleh [KellyRepository.calculateKellyFromHistoricalData]
/// kalau backend mengembalikan status UNAVAILABLE (bukan error HTTP)
/// -- mis. Massive rate limit/auth/network, symbol tidak valid, atau
/// observasi historis tidak cukup. `reason` adalah pesan APA ADANYA
/// dari backend, TIDAK PERNAH dikarang di sini.
class KellyDataUnavailableException implements Exception {
  final String reason;
  const KellyDataUnavailableException(this.reason);

  @override
  String toString() => reason;
}

class KellyRepository {
  final Dio _dio;

  KellyRepository(this._dio);

  Future<KellyResult> calculateBinaryKelly({
    required double winProbability,
    required double winLossRatio,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/kelly/calculate',
      data: {
        'mode': 'binary',
        'win_probability': winProbability,
        'win_loss_ratio': winLossRatio,
      },
    );
    return KellyResult.fromJson(response.data as Map<String, dynamic>);
  }

  Future<KellyResult> calculateContinuousKelly({
    required double expectedReturn,
    required double variance,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/kelly/calculate',
      data: {
        'mode': 'continuous',
        'expected_return': expectedReturn,
        'variance': variance,
      },
    );
    return KellyResult.fromJson(response.data as Map<String, dynamic>);
  }

  /// POST /kelly/historical (SUDAH ADA di backend sejak sebelum
  /// milestone ini -- gap-nya murni di sisi Flutter) -- HANYA mode
  /// continuous (lihat CalculateKellyFromHistoricalDataUseCase, mode
  /// binary tidak bisa diturunkan dari deret return). `expectedReturn`/
  /// `variance` DITURUNKAN backend dari harga historis riil, BUKAN
  /// dihitung ulang di Flutter. Melempar
  /// [KellyDataUnavailableException] kalau backend mengembalikan
  /// status UNAVAILABLE.
  Future<KellyHistoricalResult> calculateKellyFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/kelly/historical',
      data: {
        'symbol': symbol,
        'start_date': _formatDate(startDate),
        'end_date': _formatDate(endDate),
      },
    );
    final body = response.data as Map<String, dynamic>;
    if (body['status'] == 'UNAVAILABLE') {
      throw KellyDataUnavailableException(
        body['reason'] as String? ??
            'Historical data unavailable for this request.',
      );
    }
    return KellyHistoricalResult.fromJson(body);
  }

  String _formatDate(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }
}

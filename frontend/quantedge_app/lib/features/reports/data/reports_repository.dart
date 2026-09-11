import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/portfolio_report.dart';

class ReportsRepository {
  final Dio _dio;

  ReportsRepository(this._dio);

  /// Format YYYY-MM-DD (kontrak backend, lihat reports_router.py) --
  /// ditulis manual (bukan pakai package intl) mengikuti pola yang sama
  /// dengan EconomicCalendarRepository/NewsRepository.
  static String _formatDate(DateTime date) {
    final year = date.year.toString().padLeft(4, '0');
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    return '$year-$month-$day';
  }

  Future<PortfolioReport> getPortfolioReport(
      {DateTime? start, DateTime? end}) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/reports/portfolio',
      queryParameters: {
        if (start != null) 'start': _formatDate(start),
        if (end != null) 'end': _formatDate(end),
      },
    );

    return PortfolioReport.fromJson(response.data as Map<String, dynamic>);
  }
}

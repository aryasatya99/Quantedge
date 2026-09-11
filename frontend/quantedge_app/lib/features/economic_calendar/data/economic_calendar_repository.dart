import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/economic_event.dart';
import '../domain/event_impact.dart';

class EconomicCalendarRepository {
  final Dio _dio;

  EconomicCalendarRepository(this._dio);

  /// Format YYYY-MM-DD (kontrak backend, lihat economic_calendar_router.py)
  /// -- ditulis manual (bukan pakai package intl) supaya tidak menambah
  /// dependency baru untuk kebutuhan sekecil ini.
  static String _formatDate(DateTime date) {
    final year = date.year.toString().padLeft(4, '0');
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    return '$year-$month-$day';
  }

  Future<List<EconomicEvent>> getEvents({
    required DateTime from,
    required DateTime to,
    String? country,
    String? currency,
    EventImpact? impact,
  }) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/economic-calendar',
      queryParameters: {
        'from': _formatDate(from),
        'to': _formatDate(to),
        if (country != null && country.isNotEmpty) 'country': country,
        if (currency != null && currency.isNotEmpty) 'currency': currency,
        if (impact != null) 'impact': impact.apiValue,
      },
    );

    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => EconomicEvent.fromJson(json as Map<String, dynamic>))
        .toList();
  }
}

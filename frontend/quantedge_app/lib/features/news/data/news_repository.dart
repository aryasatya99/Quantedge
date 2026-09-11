import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/news_article.dart';

class NewsRepository {
  final Dio _dio;

  NewsRepository(this._dio);

  /// Format YYYY-MM-DD (kontrak backend, lihat news_router.py) -- ditulis
  /// manual (bukan pakai package intl) mengikuti pola yang sama dengan
  /// EconomicCalendarRepository, supaya tidak menambah dependency baru.
  static String _formatDate(DateTime date) {
    final year = date.year.toString().padLeft(4, '0');
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    return '$year-$month-$day';
  }

  Future<NewsPage> getNews({
    String? symbol,
    String? category,
    String? source,
    String? search,
    DateTime? from,
    DateTime? to,
    int page = 1,
    int pageSize = 20,
  }) async {
    final response = await _dio.get(
      '${AppConstants.baseUrl}/news',
      queryParameters: {
        if (symbol != null && symbol.isNotEmpty) 'symbol': symbol,
        if (category != null && category.isNotEmpty) 'category': category,
        if (source != null && source.isNotEmpty) 'source': source,
        if (search != null && search.isNotEmpty) 'search': search,
        if (from != null) 'from': _formatDate(from),
        if (to != null) 'to': _formatDate(to),
        'page': page,
        'page_size': pageSize,
      },
    );

    return NewsPage.fromJson(response.data as Map<String, dynamic>);
  }
}

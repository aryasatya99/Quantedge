import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/news_repository.dart';
import 'news_state.dart';

final newsRepositoryProvider = Provider<NewsRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return NewsRepository(dio);
});

final newsNotifierProvider =
    StateNotifierProvider<NewsNotifier, NewsState>((ref) {
  return NewsNotifier(ref.watch(newsRepositoryProvider));
});

class NewsNotifier extends StateNotifier<NewsState> {
  final NewsRepository _repository;

  String? _lastSymbol;
  String? _lastCategory;
  String? _lastSource;
  String? _lastSearch;
  int _lastPageSize = 20;

  NewsNotifier(this._repository) : super(const NewsState.initial());

  Future<void> loadNews({
    String? symbol,
    String? category,
    String? source,
    String? search,
    int page = 1,
    int pageSize = 20,
  }) async {
    _lastSymbol = symbol;
    _lastCategory = category;
    _lastSource = source;
    _lastSearch = search;
    _lastPageSize = pageSize;

    state = const NewsState.loading();
    try {
      final result = await _repository.getNews(
        symbol: symbol,
        category: category,
        source: source,
        search: search,
        page: page,
        pageSize: pageSize,
      );

      state = result.articles.isEmpty
          ? const NewsState.empty()
          : NewsState.success(result);
    } on DioException catch (e) {
      state = NewsState.error(_mapDioException(e));
    } catch (e) {
      state = NewsState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  /// Memuat ulang halaman pertama dengan filter yang sama seperti
  /// request terakhir -- dipakai untuk tombol Refresh dan Retry.
  Future<void> refresh() {
    return loadNews(
      symbol: _lastSymbol,
      category: _lastCategory,
      source: _lastSource,
      search: _lastSearch,
      page: 1,
      pageSize: _lastPageSize,
    );
  }

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    if (e.response?.statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    return 'Gagal memuat berita.';
  }
}

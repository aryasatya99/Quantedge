import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/reports_repository.dart';
import 'reports_state.dart';

final reportsRepositoryProvider = Provider<ReportsRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return ReportsRepository(dio);
});

final reportsNotifierProvider =
    StateNotifierProvider<ReportsNotifier, ReportsState>((ref) {
  return ReportsNotifier(ref.watch(reportsRepositoryProvider));
});

class ReportsNotifier extends StateNotifier<ReportsState> {
  final ReportsRepository _repository;

  DateTime? _lastStart;
  DateTime? _lastEnd;

  ReportsNotifier(this._repository) : super(const ReportsState.initial());

  Future<void> loadReport({DateTime? start, DateTime? end}) async {
    _lastStart = start;
    _lastEnd = end;

    state = const ReportsState.loading();
    try {
      final result =
          await _repository.getPortfolioReport(start: start, end: end);
      state = result.holdings.isEmpty
          ? const ReportsState.empty()
          : ReportsState.success(result);
    } on DioException catch (e) {
      state = ReportsState.error(_mapDioException(e));
    } catch (e) {
      state = ReportsState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  /// Memuat ulang laporan dengan periode yang sama seperti request
  /// terakhir -- dipakai untuk tombol Refresh dan Retry.
  Future<void> refresh() {
    return loadReport(start: _lastStart, end: _lastEnd);
  }

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    if (e.response?.statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    return 'Gagal memuat laporan portfolio.';
  }
}

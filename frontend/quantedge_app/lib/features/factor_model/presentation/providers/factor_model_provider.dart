import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/factor_model_repository.dart';
import 'factor_model_state.dart';

final factorModelRepositoryProvider = Provider<FactorModelRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return FactorModelRepository(dio);
});

final factorModelNotifierProvider =
    StateNotifierProvider<FactorModelNotifier, FactorModelState>((ref) {
  return FactorModelNotifier(ref.watch(factorModelRepositoryProvider));
});

class FactorModelNotifier extends StateNotifier<FactorModelState> {
  final FactorModelRepository _repository;

  FactorModelNotifier(this._repository)
      : super(const FactorModelState.initial());

  Future<void> loadAnalysis() async {
    state = const FactorModelState.loading();
    try {
      final result = await _repository.analyzeFactorModel();
      state = result.factors.isEmpty
          ? const FactorModelState.empty()
          : FactorModelState.success(result);
    } on DioException catch (e) {
      state = FactorModelState.error(_mapDioException(e));
    } catch (e) {
      state = FactorModelState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  Future<void> refresh() => loadAnalysis();

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    if (e.response?.statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    return 'Gagal memuat analisis factor model.';
  }
}

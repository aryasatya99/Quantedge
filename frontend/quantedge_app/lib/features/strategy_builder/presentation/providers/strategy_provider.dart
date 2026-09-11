import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/strategy_repository.dart';
import '../../domain/ml_model_detail.dart';
import '../../domain/ml_model_summary.dart';
import 'strategy_list_state.dart';

final strategyRepositoryProvider = Provider<StrategyRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return StrategyRepository(dio);
});

/// Model discovery untuk picker ML_SIGNAL/ML_PROBABILITY di Strategy
/// Builder -- `symbol` (family parameter) null/kosong berarti tanpa
/// filter (semua model). GET /ml/models bersifat global/publik, TIDAK
/// butuh JWT (lihat StrategyRepository.getMlModels).
final mlModelsProvider =
    FutureProvider.family<List<MLModelSummary>, String?>((ref, symbol) async {
  final repository = ref.watch(strategyRepositoryProvider);
  return repository.getMlModels(symbol: symbol);
});

/// Model detail (metrik evaluasi) untuk model yang SEDANG dipilih di
/// picker Strategy Builder -- family key (symbol, modelName) berubah
/// setiap kali model/symbol berganti, jadi provider ini SECARA
/// OTOMATIS tidak pernah menampilkan metrik model sebelumnya (lihat
/// StrategyRepository.getMlModelDetail, GET /ml/models bersifat
/// global/publik, TIDAK butuh JWT).
typedef MLModelDetailKey = ({String symbol, String modelName});

final mlModelDetailProvider =
    FutureProvider.family<MLModelDetail, MLModelDetailKey>((ref, key) async {
  final repository = ref.watch(strategyRepositoryProvider);
  return repository.getMlModelDetail(
      symbol: key.symbol, modelName: key.modelName);
});

final strategyListNotifierProvider =
    StateNotifierProvider<StrategyListNotifier, StrategyListState>((ref) {
  return StrategyListNotifier(ref.watch(strategyRepositoryProvider));
});

class StrategyListNotifier extends StateNotifier<StrategyListState> {
  final StrategyRepository _repository;

  StrategyListNotifier(this._repository)
      : super(const StrategyListState.initial());

  Future<void> loadStrategies() async {
    state = const StrategyListState.loading();
    try {
      final strategies = await _repository.listStrategies();
      state = strategies.isEmpty
          ? const StrategyListState.empty()
          : StrategyListState.success(strategies);
    } on DioException catch (e) {
      state = StrategyListState.error(_mapDioException(e));
    } catch (e) {
      state = StrategyListState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  Future<void> deleteStrategy(String id) async {
    try {
      await _repository.deleteStrategy(id);
      await loadStrategies();
    } on DioException catch (e) {
      state = StrategyListState.error(_mapDioException(e));
    }
  }

  Future<void> refresh() => loadStrategies();

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    if (e.response?.statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    return 'Gagal memuat strategi.';
  }
}

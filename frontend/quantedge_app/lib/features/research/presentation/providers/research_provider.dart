import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/research_repository.dart';
import 'research_state.dart';

final researchRepositoryProvider = Provider<ResearchRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return ResearchRepository(dio);
});

final researchNotifierProvider =
    StateNotifierProvider<ResearchNotifier, ResearchState>((ref) {
  return ResearchNotifier(ref.watch(researchRepositoryProvider));
});

class ResearchNotifier extends StateNotifier<ResearchState> {
  final ResearchRepository _repository;

  ResearchNotifier(this._repository) : super(const ResearchState.initial());

  Future<void> runAnalysis({
    required List<double> prices,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    required bool includeTrades,
    required bool includeRisk,
  }) async {
    state = const ResearchState.loading();
    try {
      final result = await _repository.analyze(
        prices: prices,
        shortWindow: shortWindow,
        longWindow: longWindow,
        initialCapital: initialCapital,
        includeTrades: includeTrades,
        includeRisk: includeRisk,
      );
      state = ResearchState.success(result);
    } on DioException catch (e) {
      state = ResearchState.error(_mapDioException(e));
    } catch (e) {
      state = ResearchState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  Future<void> runAnalysisFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    required bool includeTrades,
    required bool includeRisk,
    String? benchmarkSymbol,
  }) async {
    state = const ResearchState.loading();
    try {
      final result = await _repository.analyzeFromHistoricalData(
        symbol: symbol,
        startDate: startDate,
        endDate: endDate,
        shortWindow: shortWindow,
        longWindow: longWindow,
        initialCapital: initialCapital,
        includeTrades: includeTrades,
        includeRisk: includeRisk,
        benchmarkSymbol: benchmarkSymbol,
      );
      state = ResearchState.success(result);
    } on ResearchDataUnavailableException catch (e) {
      state = ResearchState.error(e.reason);
    } on DioException catch (e) {
      state = ResearchState.error(_mapDioException(e));
    } catch (e) {
      state = ResearchState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    final statusCode = e.response?.statusCode;
    if (statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    if (statusCode == 422 || statusCode == 400) {
      return 'Parameter riset tidak valid.';
    }
    if (statusCode == 429) {
      return 'Terlalu banyak permintaan. Coba lagi sebentar lagi.';
    }
    return 'Gagal menjalankan analisis riset.';
  }
}

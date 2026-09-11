import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/economic_calendar_repository.dart';
import '../../domain/event_impact.dart';
import 'economic_calendar_state.dart';

final economicCalendarRepositoryProvider =
    Provider<EconomicCalendarRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return EconomicCalendarRepository(dio);
});

final economicCalendarNotifierProvider =
    StateNotifierProvider<EconomicCalendarNotifier, EconomicCalendarState>(
        (ref) {
  return EconomicCalendarNotifier(
      ref.watch(economicCalendarRepositoryProvider));
});

class EconomicCalendarNotifier extends StateNotifier<EconomicCalendarState> {
  final EconomicCalendarRepository _repository;

  EconomicCalendarNotifier(this._repository)
      : super(const EconomicCalendarState.initial());

  Future<void> loadEvents({
    required DateTime from,
    required DateTime to,
    String? country,
    String? currency,
    EventImpact? impact,
  }) async {
    state = const EconomicCalendarState.loading();
    try {
      final events = await _repository.getEvents(
        from: from,
        to: to,
        country: country,
        currency: currency,
        impact: impact,
      );

      state = events.isEmpty
          ? const EconomicCalendarState.empty()
          : EconomicCalendarState.success(events);
    } on DioException catch (e) {
      state = EconomicCalendarState.error(_mapDioException(e));
    } catch (e) {
      state =
          EconomicCalendarState.error('Terjadi kesalahan tidak terduga: $e');
    }
  }

  String _mapDioException(DioException e) {
    final data = e.response?.data;
    if (data is Map && data.containsKey('detail')) {
      return data['detail'].toString();
    }
    if (e.response?.statusCode == null) {
      return 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }
    return 'Gagal memuat kalender ekonomi.';
  }
}

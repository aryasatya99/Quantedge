import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/health_repository.dart';
import '../../domain/health_status.dart';

/// Provider untuk instance HealthRepository.
///
/// Menggunakan Riverpod Provider (bukan StateProvider/StateNotifier) karena
/// repository ini tidak punya state internal — ia hanya "alat" untuk
/// melakukan network call.
final healthRepositoryProvider = Provider<HealthRepository>((ref) {
  return HealthRepository();
});

/// FutureProvider untuk mengambil status kesehatan backend.
///
/// FutureProvider dipilih karena kita ingin hasil health check tetap
/// ter-cache selama app berjalan, kecuali user eksplisit me-refresh.
final healthStatusProvider = FutureProvider<HealthStatus>((ref) async {
  final repository = ref.watch(healthRepositoryProvider);
  return repository.checkBackendHealth();
});

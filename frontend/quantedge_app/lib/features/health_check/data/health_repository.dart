import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/health_status.dart';

/// Repository: HealthRepository
///
/// Bertanggung jawab murni untuk komunikasi dengan backend API.
/// Mengembalikan domain entity (HealthStatus), bukan raw JSON, sehingga
/// layer presentation (UI) tidak perlu tahu detail struktur response API.
class HealthRepository {
  final Dio _dio;

  HealthRepository({Dio? dio}) : _dio = dio ?? Dio();

  Future<HealthStatus> checkBackendHealth() async {
    final response = await _dio.get('${AppConstants.baseUrl}/health');
    return HealthStatus.fromJson(response.data as Map<String, dynamic>);
  }
}

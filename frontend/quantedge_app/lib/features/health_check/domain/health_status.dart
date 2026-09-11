/// Domain Entity: HealthStatus
///
/// Merepresentasikan hasil pengecekan kesehatan backend secara murni,
/// tanpa bergantung pada package HTTP/JSON apapun. Ini adalah cerminan
/// dari domain entity yang sama di backend (app/domain/entities/health.py).
class HealthStatus {
  final bool isHealthy;
  final String serviceName;
  final String version;
  final DateTime checkedAt;

  const HealthStatus({
    required this.isHealthy,
    required this.serviceName,
    required this.version,
    required this.checkedAt,
  });

  factory HealthStatus.fromJson(Map<String, dynamic> json) {
    return HealthStatus(
      isHealthy: json['is_healthy'] as bool,
      serviceName: json['service_name'] as String,
      version: json['version'] as String,
      checkedAt: DateTime.parse(json['checked_at'] as String),
    );
  }
}

/// Domain Enum: EventImpact
///
/// Tingkat dampak event kalender ekonomi terhadap pasar, sesuai kontrak
/// backend (GET /economic-calendar, field `impact`).
enum EventImpact {
  low,
  medium,
  high;

  /// Nilai string yang dipakai backend (uppercase), untuk parsing response
  /// dan untuk query parameter filter.
  String get apiValue {
    switch (this) {
      case EventImpact.low:
        return 'LOW';
      case EventImpact.medium:
        return 'MEDIUM';
      case EventImpact.high:
        return 'HIGH';
    }
  }

  static EventImpact fromApiValue(String value) {
    switch (value.toUpperCase()) {
      case 'LOW':
        return EventImpact.low;
      case 'MEDIUM':
        return EventImpact.medium;
      case 'HIGH':
        return EventImpact.high;
      default:
        throw ArgumentError('Impact tidak dikenal: $value');
    }
  }

  String get label {
    switch (this) {
      case EventImpact.low:
        return 'LOW';
      case EventImpact.medium:
        return 'MEDIUM';
      case EventImpact.high:
        return 'HIGH';
    }
  }
}

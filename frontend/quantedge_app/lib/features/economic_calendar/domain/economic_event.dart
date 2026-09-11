import 'event_impact.dart';

/// Domain Entity: EconomicEvent
///
/// Merepresentasikan satu event kalender ekonomi, diambil dari
/// GET /economic-calendar. `previous`/`forecast`/`actual`/`unit` bertipe
/// nullable karena backend TIDAK PERNAH memalsukan data yang belum
/// tersedia (event yang belum terjadi selalu punya actual == null) --
/// UI wajib menampilkan "N/A", bukan default angka.
class EconomicEvent {
  final String id;
  final String event;
  final String country;
  final String currency;
  final DateTime dateTime;
  final EventImpact impact;
  final double? previous;
  final double? forecast;
  final double? actual;
  final String? unit;
  final String source;

  const EconomicEvent({
    required this.id,
    required this.event,
    required this.country,
    required this.currency,
    required this.dateTime,
    required this.impact,
    required this.previous,
    required this.forecast,
    required this.actual,
    required this.unit,
    required this.source,
  });

  factory EconomicEvent.fromJson(Map<String, dynamic> json) {
    return EconomicEvent(
      id: json['id'] as String,
      event: json['event'] as String,
      country: json['country'] as String,
      currency: json['currency'] as String,
      dateTime: DateTime.parse(json['datetime'] as String).toLocal(),
      impact: EventImpact.fromApiValue(json['impact'] as String),
      previous: (json['previous'] as num?)?.toDouble(),
      forecast: (json['forecast'] as num?)?.toDouble(),
      actual: (json['actual'] as num?)?.toDouble(),
      unit: json['unit'] as String?,
      source: json['source'] as String,
    );
  }
}

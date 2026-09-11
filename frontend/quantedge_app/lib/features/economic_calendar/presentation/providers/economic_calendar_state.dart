import '../../domain/economic_event.dart';

sealed class EconomicCalendarState {
  const EconomicCalendarState();

  const factory EconomicCalendarState.initial() = EconomicCalendarInitial;
  const factory EconomicCalendarState.loading() = EconomicCalendarLoading;
  const factory EconomicCalendarState.success(List<EconomicEvent> events) =
      EconomicCalendarSuccess;
  const factory EconomicCalendarState.empty() = EconomicCalendarEmpty;
  const factory EconomicCalendarState.error(String message) =
      EconomicCalendarError;
}

class EconomicCalendarInitial extends EconomicCalendarState {
  const EconomicCalendarInitial();
}

class EconomicCalendarLoading extends EconomicCalendarState {
  const EconomicCalendarLoading();
}

class EconomicCalendarSuccess extends EconomicCalendarState {
  final List<EconomicEvent> events;
  const EconomicCalendarSuccess(this.events);
}

class EconomicCalendarEmpty extends EconomicCalendarState {
  const EconomicCalendarEmpty();
}

class EconomicCalendarError extends EconomicCalendarState {
  final String message;
  const EconomicCalendarError(this.message);
}

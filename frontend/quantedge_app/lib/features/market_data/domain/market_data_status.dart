/// How fresh/trustworthy a displayed price is -- used so the UI never
/// claims "LIVE" merely because a WebSocket connection exists. A trade
/// is only LIVE while its REAL provider timestamp (`LiveTrade.timestamp`,
/// never fabricated) is recent; once it goes stale, the badge honestly
/// downgrades to DELAYED (falling back to the last REST quote) rather
/// than keep claiming a live feed that has gone silent.
enum MarketDataStatus {
  /// A real trade was received from the provider within [liveStaleAfter].
  live,

  /// A real price exists (REST quote, or a live trade older than
  /// [liveStaleAfter]) but is not a fresh live tick.
  delayed,

  /// No real price is available at all yet (still loading/errored).
  unavailable,
}

/// How long a received trade counts as "live" before it's considered
/// stale -- chosen to comfortably cover the gap between individual
/// trades on a moderately active symbol without ever implying
/// staleness is itself a real-time signal.
const Duration liveStaleAfter = Duration(seconds: 10);

/// Determines [MarketDataStatus] from a real trade timestamp (if any)
/// and whether a real price is available at all, evaluated against
/// `now`. Never fabricates a status from the absence of data.
MarketDataStatus marketDataStatusFor({
  required DateTime? lastTradeTimestamp,
  required bool hasAnyRealPrice,
  required DateTime now,
}) {
  if (lastTradeTimestamp != null &&
      now.difference(lastTradeTimestamp) < liveStaleAfter) {
    return MarketDataStatus.live;
  }
  if (hasAnyRealPrice) {
    return MarketDataStatus.delayed;
  }
  return MarketDataStatus.unavailable;
}

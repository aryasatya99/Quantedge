import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../domain/live_candle.dart';
import '../domain/live_trade.dart';

/// Satu koneksi WebSocket bersama untuk SEMUA symbol yang di-subscribe
/// di seluruh app (Watchlist rows + Markets detail, dst).
///
/// PENTING: `connect()` dipanggil dari `liveTradeStreamProvider`, yang
/// merupakan `.family` provider -- artinya `connect()` akan terpanggil
/// SEKALI PER SYMBOL BERBEDA yang sedang aktif (mis. 5 baris Watchlist
/// + 1 symbol Markets = 6 pemanggilan). Sebelumnya, tiap pemanggilan
/// membuat `WebSocketChannel` BARU dan menimpa `_channel`, sehingga
/// koneksi-koneksi sebelumnya jadi yatim (tidak pernah ditutup, tidak
/// lagi bisa menerima subscribe/unsubscribe yang benar karena
/// `_channel` sudah menunjuk ke koneksi lain) -- inilah race condition
/// yang menyebabkan live tick tidak sampai secara konsisten. `connect()`
/// sekarang idempotent: hanya membuat SATU `WebSocketChannel` dan SATU
/// broadcast stream mentah (JSON belum diklasifikasikan), dipakai ulang
/// oleh semua pemanggil berikutnya lewat `tradeStream`/`candleStream`.
///
/// Server mengirim tiga bentuk pesan lewat socket yang SAMA:
/// - trade mentah: `{"t","p","v","s"}` (tanpa "type")
/// - candle live:  `{"type":"candle", ...}` (lihat LiveCandleAggregator)
/// - error:        `{"type":"error", "reason":"UNSUPPORTED_MARKET", ...}`
class MarketDataWebSocketService {
  WebSocketChannel? _channel;
  Stream<Map<String, dynamic>>? _rawBroadcastStream;
  Stream<LiveTrade>? _tradeStream;
  Stream<LiveCandle>? _candleStream;
  Stream<MarketDataWsError>? _errorStream;

  Stream<Map<String, dynamic>> _connectRaw(String wsUrl) {
    if (_channel == null) {
      _channel = WebSocketChannel.connect(Uri.parse(wsUrl));
      _rawBroadcastStream = _channel!.stream
          .map((raw) => json.decode(raw as String) as Map<String, dynamic>)
          .map((decoded) {
        // Proof-of-latency log (step 1 of the realtime chain: "WebSocket
        // received"). Runs synchronously inside the same `.map()` that
        // hands the event onward -- purely a side-effect print, adds no
        // delay/buffering/debounce of its own. Debug-only: `.map` on a
        // broadcast stream re-runs per listener, so an ungated per-tick
        // print both spams release logs and looks like a double emission.
        if (kDebugMode) debugPrint('[LiveWS] RECEIVED raw=$decoded');
        return decoded;
      }).asBroadcastStream();
    }
    return _rawBroadcastStream!;
  }

  /// Stream trade REAL untuk semua symbol (filter per-symbol dilakukan
  /// oleh caller, sama seperti sebelumnya). Nama dipertahankan untuk
  /// backward-compat dengan `liveTradeStreamProvider` dan fakes di test.
  Stream<LiveTrade> connect(String wsUrl) {
    _tradeStream ??= _connectRaw(wsUrl)
        .where((json) => json['type'] == null)
        .map(LiveTrade.fromJson)
        .map((trade) {
      if (kDebugMode) {
        debugPrint('[LiveWS] TRADE PARSED symbol=${trade.symbol} '
            'price=${trade.price} t=${trade.timestamp}');
      }
      return trade;
    }).asBroadcastStream();
    return _tradeStream!;
  }

  /// Stream candle live -- HANYA dibangun dari trade real oleh backend
  /// (`LiveCandleAggregator`), tidak pernah fabricated di sisi client.
  /// Instance-nya di-cache sama seperti `connect()`, supaya berulang
  /// kali dipanggil (mis. `.family` provider per symbol/timeframe) tetap
  /// memakai SATU broadcast stream, bukan derivasi baru setiap kali.
  Stream<LiveCandle> candleStream(String wsUrl) {
    _connectRaw(wsUrl);
    _candleStream ??= _rawBroadcastStream!
        .where((json) => json['type'] == 'candle')
        .map(LiveCandle.fromJson)
        .map((candle) {
      if (kDebugMode) {
        debugPrint('[LiveWS] CANDLE PARSED symbol=${candle.symbol} '
            'timeframe=${candle.timeframe} bucketStart=${candle.bucketStart} '
            'o=${candle.open} h=${candle.high} l=${candle.low} c=${candle.close} '
            'closed=${candle.closed}');
      }
      return candle;
    }).asBroadcastStream();
    return _candleStream!;
  }

  /// Stream error protokol (mis. symbol termasuk pasar yang tidak
  /// didukung provider apa pun -- lihat UNSUPPORTED_MARKET di backend).
  Stream<MarketDataWsError> errorStream(String wsUrl) {
    _connectRaw(wsUrl);
    _errorStream ??= _rawBroadcastStream!
        .where((json) => json['type'] == 'error')
        .map(MarketDataWsError.fromJson)
        .asBroadcastStream();
    return _errorStream!;
  }

  void subscribe(String symbol) {
    _channel?.sink.add(json.encode({'action': 'subscribe', 'symbol': symbol}));
  }

  void unsubscribe(String symbol) {
    _channel?.sink
        .add(json.encode({'action': 'unsubscribe', 'symbol': symbol}));
  }

  void subscribeCandles(String symbol, String timeframe) {
    _channel?.sink.add(json.encode({
      'action': 'subscribe_candles',
      'symbol': symbol,
      'timeframe': timeframe,
    }));
  }

  void unsubscribeCandles(String symbol, String timeframe) {
    _channel?.sink.add(json.encode({
      'action': 'unsubscribe_candles',
      'symbol': symbol,
      'timeframe': timeframe,
    }));
  }

  void disconnect() {
    _channel?.sink.close();
    _channel = null;
    _rawBroadcastStream = null;
    _tradeStream = null;
    _candleStream = null;
    _errorStream = null;
  }
}

class MarketDataWsError {
  final String symbol;
  final String reason;
  final String message;

  const MarketDataWsError(
      {required this.symbol, required this.reason, required this.message});

  factory MarketDataWsError.fromJson(Map<String, dynamic> json) {
    return MarketDataWsError(
      symbol: json['symbol'] as String? ?? '',
      reason: json['reason'] as String? ?? 'UNKNOWN',
      message: json['message'] as String? ?? '',
    );
  }
}

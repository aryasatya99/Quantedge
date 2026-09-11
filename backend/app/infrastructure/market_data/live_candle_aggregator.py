"""
Infrastructure: LiveCandleAggregator

Membangun candle OHLCV LIVE dari trade REAL yang masuk lewat
MarketDataBroadcaster -- TIDAK PERNAH mengarang/interpolasi harga.

Untuk setiap (symbol, timeframe) yang di-subscribe, setiap trade masuk
menentukan bucket waktu (floor(timestamp / timeframe_seconds)):
- Bucket baru -> candle baru: open = high = low = close = harga trade.
- Bucket sama -> update: high = max(high, harga), low = min(low, harga),
  close = harga (SELALU harga trade TERAKHIR pada bucket ini), volume
  bertambah.

Saat bucket baru terbentuk, candle SEBELUMNYA dianggap "closed" (final)
dan candle baru "not closed" (masih terbentuk) -- keduanya dikembalikan
oleh `on_trade()` supaya caller (broadcaster) bisa broadcast candle yang
baru saja final (`closed=True`) sekali, lalu candle yang sedang berjalan
setiap trade berikutnya (`closed=False`).

Murni/sinkron dan tidak menyentuh WebSocket/IO apa pun -- supaya bisa
diuji hanya dengan urutan trade, tanpa mock jaringan.

M22 Phase 2 -- ORDERING GUARANTEES (dan batasnya):

1. Bucket regression guard: kalau trade masuk dengan bucket_start_ms
   LEBIH LAMA dari bucket yang SEDANG terbuka (mis. trade telat/network
   reordering yang timestamp-nya jatuh ke bucket sebelumnya), trade
   tersebut DIBUANG (tidak mengubah state apa pun), bukan diproses
   seolah memicu rollover ke bucket baru. SEBELUM fix ini, trade telat
   seperti ini akan (a) memfinalisasi candle yang SEDANG berjalan
   secara prematur/salah, lalu (b) membuka "candle baru" untuk bucket
   yang sudah lewat, yang kemudian ROLLOVER LAGI begitu trade
   berikutnya (yang benar, untuk bucket sekarang) tiba -- efeknya
   candle sekarang di-reset dari nol (volume/high/low sebelumnya
   HILANG) dan dua event "closed" dikirim untuk satu bucket yang sama.
   Ini corruption OHLCV nyata, bukan cuma kosmetik.

2. Open/close chronological correctness: `open` HARUS harga trade yang
   secara KRONOLOGIS paling awal dalam bucket, `close` HARUS harga
   trade yang secara KRONOLOGIS paling akhir -- BUKAN "trade pertama/
   terakhir yang diproses". Kalau trade dalam bucket yang SAMA tiba
   tidak berurutan (network reordering, TANPA melewati batas bucket),
   `open`/`close` sekarang dikoreksi memakai `trade_timestamp_ms` yang
   sudah tersedia di setiap panggilan -- TIDAK ADA data/ID baru yang
   di-invent. `high`/`low`/`volume` sudah order-independent dari
   awalnya (max/min/sum), tidak berubah.

3. TIDAK diimplementasikan (batasan arsitektur, didokumentasikan, BUKAN
   diam-diam diabaikan): deteksi TRADE DUPLIKAT (trade yang SAMA
   diterima dua kali, mis. akibat replay saat reconnect Finnhub).
   Payload trade yang sampai ke `on_trade()` (lihat
   MarketDataBroadcaster._on_trade_received) HANYA berisi price/volume/
   timestamp/symbol -- TIDAK ADA trade ID unik dari Finnhub yang
   di-parse/diteruskan ke sini. Dua trade BERBEDA yang kebetulan punya
   price+volume+timestamp identik (mungkin terjadi pada market yang
   sangat aktif, resolusi timestamp milidetik) TIDAK BISA dibedakan
   dari satu trade yang diterima dua kali TANPA field identitas asli
   dari vendor. Membuat ID sintetis dari price+timestamp BERISIKO
   salah membuang trade asli yang kebetulan kembar. Untuk mendukung
   deduplication yang aman, dibutuhkan trade ID unik asli dari vendor.

   M22 Phase 3 (audit): DIVERIFIKASI LANGSUNG -- skema pesan trade
   WebSocket Finnhub HANYA berisi `p` (price), `s` (symbol), `t`
   (timestamp ms), `v` (volume), dan opsional `c` (trade conditions --
   array kode kategori seperti "regular sale"/"odd lot", BUKAN
   identitas unik per trade, sering sama di banyak trade berbeda).
   TIDAK ADA field trade ID/sequence number di skema resmi Finnhub
   untuk trade message ini -- deduplication trade yang aman TIDAK BISA
   diimplementasikan di layer mana pun pada pipeline ini dengan data
   provider yang tersedia saat ini. Ini bukan lagi dugaan/placeholder
   ("kalau tersedia") -- sudah dikonfirmasi TIDAK tersedia.
"""

from dataclasses import dataclass, replace

TIMEFRAME_SECONDS: dict[str, int] = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "4h": 14400,
    # 24 jam -- crypto trading 24/7 jadi bucket "1D" di sini murni ukuran
    # waktu tetap (86400 detik dari epoch UTC), BUKAN sesi bursa manapun
    # (tidak ada konsep "market close" untuk crypto). Ditambahkan untuk
    # menutup gap M21: sebelum ini, subscribe_candles dengan timeframe
    # "1D" (default tab MarketSymbolDetail di Flutter) memicu ValueError
    # di sini yang MEMATIKAN listener WebSocket Finnhub yang di-share
    # SEMUA symbol/client (lihat FinnhubWebSocketClient._listen()).
    "1D": 86400,
}


@dataclass(frozen=True)
class LiveCandle:
    symbol: str
    timeframe: str
    bucket_start_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    closed: bool


class LiveCandleAggregator:
    """Menyimpan candle live per (symbol, timeframe), diperbarui dari trade REAL."""

    def __init__(self) -> None:
        self._open_candles: dict[tuple[str, str], LiveCandle] = {}
        # Timestamp trade paling AWAL/AKHIR (kronologis) yang sudah
        # diproses untuk bucket yang SEDANG terbuka -- dipakai HANYA
        # untuk menentukan apakah trade berikutnya boleh mengoreksi
        # open/close, TIDAK pernah diekspos lewat LiveCandle (format
        # wire ke client tidak berubah sama sekali).
        self._earliest_trade_ms: dict[tuple[str, str], int] = {}
        self._latest_trade_ms: dict[tuple[str, str], int] = {}

    def on_trade(
        self, symbol: str, price: float, volume: float, trade_timestamp_ms: int, timeframe: str
    ) -> tuple[LiveCandle, LiveCandle | None]:
        """
        Memproses satu trade REAL untuk (symbol, timeframe).

        Return: (candle_terkini, candle_yang_baru_saja_final_atau_None).
        Candle kedua HANYA diisi tepat sekali, saat trade ini memicu
        pembentukan bucket baru (candle bucket sebelumnya jadi final).
        """
        if timeframe not in TIMEFRAME_SECONDS:
            raise ValueError(f"Timeframe tidak didukung: {timeframe!r}")

        timeframe_ms = TIMEFRAME_SECONDS[timeframe] * 1000
        bucket_start_ms = (trade_timestamp_ms // timeframe_ms) * timeframe_ms
        key = (symbol, timeframe)
        current = self._open_candles.get(key)

        if current is not None and bucket_start_ms < current.bucket_start_ms:
            # Trade telat/out-of-order yang jatuh ke bucket SEBELUM
            # bucket yang sedang terbuka -- buang, JANGAN mundurkan
            # aggregator (lihat docstring modul, poin 1). State tidak
            # berubah sama sekali.
            return current, None

        if current is None or current.bucket_start_ms != bucket_start_ms:
            finalized = None
            if current is not None:
                finalized = replace(current, closed=True)
            new_candle = LiveCandle(
                symbol=symbol,
                timeframe=timeframe,
                bucket_start_ms=bucket_start_ms,
                open=price,
                high=price,
                low=price,
                close=price,
                volume=volume,
                closed=False,
            )
            self._open_candles[key] = new_candle
            self._earliest_trade_ms[key] = trade_timestamp_ms
            self._latest_trade_ms[key] = trade_timestamp_ms
            return new_candle, finalized

        # Bucket sama -- high/low/volume order-independent (tidak
        # berubah). open/close DIKOREKSI hanya kalau trade ini secara
        # kronologis lebih awal/akhir dari yang sudah pernah diproses
        # untuk bucket ini (lihat docstring modul, poin 2).
        earliest_seen = self._earliest_trade_ms.get(key, trade_timestamp_ms)
        latest_seen = self._latest_trade_ms.get(key, trade_timestamp_ms)
        is_new_earliest = trade_timestamp_ms <= earliest_seen
        is_new_latest = trade_timestamp_ms >= latest_seen

        updated = replace(
            current,
            open=price if is_new_earliest else current.open,
            high=max(current.high, price),
            low=min(current.low, price),
            close=price if is_new_latest else current.close,
            volume=current.volume + volume,
        )
        self._open_candles[key] = updated
        if is_new_earliest:
            self._earliest_trade_ms[key] = trade_timestamp_ms
        if is_new_latest:
            self._latest_trade_ms[key] = trade_timestamp_ms
        return updated, None

    def current_candle(self, symbol: str, timeframe: str) -> LiveCandle | None:
        return self._open_candles.get((symbol, timeframe))

    def reset(self, symbol: str, timeframe: str) -> None:
        key = (symbol, timeframe)
        self._open_candles.pop(key, None)
        self._earliest_trade_ms.pop(key, None)
        self._latest_trade_ms.pop(key, None)

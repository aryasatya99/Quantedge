"""
Use Case: GetHistoricalMarketDataUseCase

Orkestrasi "cache-aside" sederhana untuk data historis OHLCV:

1. Cek repository (PostgreSQL) -- kalau SUDAH ADA bar untuk
   symbol+interval dalam rentang yang diminta, langsung kembalikan
   (tidak pernah fetch ulang ke vendor untuk data yang sudah pernah
   diambil).
2. Kalau BELUM ADA (hasil kosong), fetch dari
   HistoricalMarketDataProvider, validasi (HistoricalPriceValidationService),
   upsert ke repository, lalu kembalikan.

Strategi ini SENGAJA sederhana (bukan gap-detection per rentang
tanggal yang hilang) sesuai instruksi brief task ("do not
over-engineer" / "a simple deterministic cache/persistence strategy is
preferred") -- didokumentasikan secara eksplisit di sini supaya
perilakunya jelas dan predictable, bukan tersembunyi.

Reusable oleh Factor Model, CAPM, Fama-French, Risk Analytics, Reports,
dan Backtesting lewat GetReturnSeriesUseCase -- SATU titik akses data
historis, bukan setiap fitur query database sendiri-sendiri.

REQUEST COALESCING PADA CACHE-MISS (concurrency audit finding):
N request konkuren untuk key IDENTIK (symbol+start_date+end_date+
interval) yang SAMA-SAMA cache-miss dulu memicu N panggilan provider
terpisah (thundering herd, terbukti lewat test dengan
MassiveHistoricalMarketDataProvider + httpx.MockTransport). `_in_flight`
adalah registry PROCESS-LOCAL (ClassVar, dibagikan lintas SEMUA instance
use case ini -- instance dibuat baru per request oleh DI, tapi
dict/lock-nya level class jadi tetap satu registry bersama per proses)
yang meng-coalesce fetch untuk key yang sama menjadi SATU asyncio.Task
yang di-share seluruh caller yang menunggu key tersebut. Key BERBEDA
(symbol/tanggal/interval apa pun berbeda) TIDAK PERNAH saling
memblokir -- masing-masing dapat Task/lock sendiri.

INI HANYA COALESCING PROCESS-LOCAL: tidak lintas proses/worker Uvicorn
lain (tidak ada distributed lock Redis) -- kalau backend dijalankan
multi-worker, tiap worker process punya registry `_in_flight` sendiri.
Ini SENGAJA -- lihat brief task "solve the confirmed single-process
thundering-herd issue with the smallest safe architectural change",
bukan distributed locking.
"""

import asyncio
from datetime import date as date_type
from datetime import timedelta
from typing import ClassVar

from app.application.dto.historical_market_data_dto import (
    GetHistoricalPricesInput,
    GetHistoricalPricesOutput,
    HistoricalPriceBarOutput,
)
from app.domain.entities.historical_price_bar import (
    INTRADAY_INTERVALS,
    HistoricalPriceBar,
    PriceInterval,
)
from app.domain.exceptions.domain_exceptions import (
    InvalidHistoricalRangeError,
    UnsupportedMarketError,
)
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.repositories.historical_price_repository import HistoricalPriceRepository
from app.domain.services.historical_price_validation_service import (
    HistoricalPriceValidationService,
)
from app.domain.value_objects.market_segment import MarketSegment, classify_symbol
from app.domain.value_objects.stock_symbol import StockSymbol

MAX_RANGE_DAYS = 3650  # ~10 tahun -- batas wajar untuk mencegah request rentang absurd.

# Root cause "1m/5m chart kosong untuk saham/index tertentu" (BUKAN
# untuk crypto): request intraday dengan rentang tanggal pendek (mis.
# lookback 1m dari Flutter -- lihat historicalLookbackFor di
# market_data_provider.dart) bisa jatuh SELURUHNYA di akhir pekan/hari
# libur bursa (mis. start=Sabtu/Minggu, end=Senin pagi sebelum market
# open) -- vendor equity (Massive) benar-benar TIDAK PUNYA bar untuk
# rentang tersebut (bukan bug parsing/symbol-mapping/interval, sudah
# dibuktikan: fungsi provider & parsing IDENTIK untuk semua interval
# intraday dan semua symbol equity, hanya bergantung pada jam bursa
# riil). Crypto (24/7) tidak pernah kena kasus ini.
#
# Kalau fetch pertama kosong, coba SEKALI LAGI dengan start_date
# dimundurkan _INTRADAY_EMPTY_RESULT_WIDEN_DAYS hari -- angka ini
# dipilih supaya SETIAP kemungkinan windows 5-hari-kalender-berurutan
# pasti mengandung minimal 3 hari kerja (weekend cuma bisa
# mengambil maksimal 2 dari 5 hari berurutan manapun), jadi rentang
# yang diperluas ini praktis selalu mencakup minimal satu sesi bursa
# penuh. HANYA SATU retry (bukan loop tak terbatas) -- kalau tetap
# kosong setelah diperluas, itu benar-benar tidak ada data (mis. symbol
# baru listing, atau libur bursa panjang), bukan lagi disembunyikan
# sebagai bug.
_INTRADAY_EMPTY_RESULT_WIDEN_DAYS = 5

# Key coalescing HARUS mencakup setiap input yang bisa mengubah data yang
# dikembalikan -- symbol saja TIDAK CUKUP (rentang tanggal/interval
# berbeda adalah request yang secara logis berbeda, tidak boleh ikut
# ter-coalesce ke fetch symbol yang sama).
_InFlightKey = tuple[str, date_type, date_type, PriceInterval]


class GetHistoricalMarketDataUseCase:
    """Use case untuk mengambil data historis OHLCV (cache-aside sederhana + request coalescing)."""

    # ClassVar SENGAJA -- instance use case ini dibuat baru per request
    # lewat DI (lihat historical_market_data_dependencies.py), tapi
    # registry in-flight harus dibagikan lintas SEMUA instance dalam satu
    # proses supaya coalescing benar-benar terjadi antar request konkuren
    # (masing-masing request punya instance use case sendiri-sendiri).
    _in_flight: ClassVar[dict[_InFlightKey, asyncio.Task]] = {}
    _in_flight_registry_lock: ClassVar[asyncio.Lock] = asyncio.Lock()

    def __init__(
        self,
        historical_price_repository: HistoricalPriceRepository,
        historical_market_data_provider: HistoricalMarketDataProvider,
    ) -> None:
        self._historical_price_repository = historical_price_repository
        self._historical_market_data_provider = historical_market_data_provider

    async def execute(self, input_data: GetHistoricalPricesInput) -> GetHistoricalPricesOutput:
        symbol = StockSymbol(input_data.symbol)
        self._validate_range(input_data.start_date, input_data.end_date)
        interval = PriceInterval(input_data.interval)

        if classify_symbol(str(symbol)) is MarketSegment.IDX_EQUITY:
            raise UnsupportedMarketError(
                f"Data historis untuk {symbol} (IDX) tidak tersedia -- tidak ada "
                "provider IDX riil yang terkonfigurasi saat ini. Lihat MarketSegment/"
                "UnsupportedMarketError -- ini status jujur, bukan data yang dipalsukan."
            )

        is_crypto = classify_symbol(str(symbol)) is MarketSegment.CRYPTO
        if interval in INTRADAY_INTERVALS or is_crypto:
            # Interval intraday SENGAJA tidak melalui cache PostgreSQL --
            # lihat docstring PriceInterval: constraint unique repository
            # berbasis `date` (bukan `timestamp`), jadi tidak aman
            # dipakai untuk >1 bar/hari. Selalu fetch fresh dari vendor.
            #
            # CRYPTO (semua interval, termasuk DAILY) JUGA selalu fetch
            # fresh, tidak pernah baca/tulis cache PostgreSQL -- lihat
            # CryptoAwareHistoricalMarketDataProvider docstring: sebelum
            # perbaikan venue-consistency ini, baris DAILY crypto yang
            # sudah pernah di-cache berasal dari Massive (venue composite
            # berbeda dari Binance/live). Membiarkan cache lama itu tetap
            # terbaca akan diam-diam mencampur venue lagi meski provider
            # routing-nya sudah benar -- persis yang harus dihindari.
            bars = await self._historical_market_data_provider.get_historical_prices(
                symbol, input_data.start_date, input_data.end_date, interval
            )
            if not bars:
                # Lihat docstring _INTRADAY_EMPTY_RESULT_WIDEN_DAYS --
                # rentang asli kemungkinan jatuh seluruhnya di luar jam
                # bursa (akhir pekan/libur), coba sekali lagi dengan
                # rentang diperluas ke belakang sebelum benar-benar
                # menyerah dengan list kosong.
                widened_start_date = input_data.start_date - timedelta(
                    days=_INTRADAY_EMPTY_RESULT_WIDEN_DAYS
                )
                bars = await self._historical_market_data_provider.get_historical_prices(
                    symbol, widened_start_date, input_data.end_date, interval
                )
            bars = HistoricalPriceValidationService.validate_and_sort(bars)
        else:
            cached_bars = await self._historical_price_repository.find_by_symbol_and_range(
                str(symbol), input_data.start_date, input_data.end_date, interval
            )

            if cached_bars:
                bars = cached_bars
            else:
                bars = await self._fetch_coalesced(
                    symbol, input_data.start_date, input_data.end_date, interval
                )

        return GetHistoricalPricesOutput(
            symbol=str(symbol),
            interval=interval.value,
            bars=[
                HistoricalPriceBarOutput(
                    date=b.date,
                    open=float(b.open),
                    high=float(b.high),
                    low=float(b.low),
                    close=float(b.close),
                    adjusted_close=float(b.adjusted_close) if b.adjusted_close is not None else None,
                    volume=b.volume,
                    timestamp=b.timestamp,
                )
                for b in bars
            ],
        )

    async def _fetch_coalesced(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        """
        Meng-coalesce fetch cache-miss untuk key yang identik menjadi SATU
        asyncio.Task yang dibagikan seluruh caller yang menunggu key
        tersebut -- key BERBEDA (symbol/tanggal/interval apa pun beda)
        selalu dapat Task/lock terpisah, tidak pernah saling memblokir.

        Lock (`_in_flight_registry_lock`) HANYA melindungi operasi
        "cek-atau-buat entry di dict" itu sendiri (sangat singkat, tidak
        pernah dipegang selama fetch HTTP berlangsung) -- ini BUKAN lock
        global yang menyerialkan seluruh historical-data request, hanya
        menyerialkan momen singkat pendaftaran Task baru ke registry.
        """
        key: _InFlightKey = (str(symbol), start_date, end_date, interval)

        async with type(self)._in_flight_registry_lock:
            task = type(self)._in_flight.get(key)
            if task is None:
                task = asyncio.ensure_future(
                    self._fetch_and_persist(symbol, start_date, end_date, interval)
                )
                task.add_done_callback(lambda _task, k=key: self._cleanup_in_flight(k, _task))
                type(self)._in_flight[key] = task

        # asyncio.shield: kalau CALLER INI di-cancel saat menunggu, hanya
        # wrapper await milik caller ini yang ter-cancel -- Task fetch yang
        # dibagikan (dan seluruh caller LAIN yang masih menunggunya) TIDAK
        # PERNAH ikut ter-cancel. Task tetap berjalan sampai selesai
        # (dimiliki oleh registry, bukan oleh satu caller manapun) dan
        # tetap membersihkan dirinya sendiri dari registry lewat
        # done_callback di atas.
        return await asyncio.shield(task)

    @classmethod
    def _cleanup_in_flight(cls, key: _InFlightKey, task: asyncio.Task) -> None:
        """
        Menghapus entry in-flight setelah Task selesai -- SUKSES, GAGAL,
        MAUPUN CANCELLED (add_done_callback dipanggil untuk ketiganya).
        Tidak pernah menyisakan entry gagal/selesai secara permanen di
        registry, supaya request berikutnya untuk key yang sama pasti
        memicu fetch baru (retry normal), bukan menunggu Task mati selamanya.
        Guard `is task` mencegah race jarang: kalau entry sudah digantikan
        Task BARU (mis. key ini sempat unregistered lalu didaftarkan ulang
        di antara selesainya Task lama dan callback ini berjalan), jangan
        hapus Task baru itu secara tidak sengaja.
        """
        if cls._in_flight.get(key) is task:
            del cls._in_flight[key]

    async def _fetch_and_persist(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        """
        SATU-SATUNYA tempat yang benar-benar memanggil provider eksternal
        untuk satu key coalescing -- dijalankan PERSIS SEKALI meskipun
        banyak caller menunggu Task ini lewat _fetch_coalesced().

        Cek cache KEDUA KALINYA (double-checked cache) di awal fungsi ini
        -- caller yang memenangkan race pendaftaran Task bisa saja baru
        benar-benar mulai berjalan SETELAH grup konkuren lain (di luar
        request coalescing ini, mis. request yang datang lebih dulu lalu
        selesai duluan) sudah menulis ke cache; tanpa cek ulang ini, Task
        akan tetap memanggil provider padahal data sudah tersedia.
        """
        cached_bars = await self._historical_price_repository.find_by_symbol_and_range(
            str(symbol), start_date, end_date, interval
        )
        if cached_bars:
            return cached_bars

        fetched_bars = await self._historical_market_data_provider.get_historical_prices(
            symbol, start_date, end_date, interval
        )
        bars = HistoricalPriceValidationService.validate_and_sort(fetched_bars)
        await self._historical_price_repository.upsert_bars(bars)
        return bars

    @staticmethod
    def _validate_range(start_date: date_type, end_date: date_type) -> None:
        if start_date > end_date:
            raise InvalidHistoricalRangeError("start_date tidak boleh setelah end_date")
        if (end_date - start_date).days > MAX_RANGE_DAYS:
            raise InvalidHistoricalRangeError(
                f"Rentang tanggal maksimal {MAX_RANGE_DAYS} hari"
            )

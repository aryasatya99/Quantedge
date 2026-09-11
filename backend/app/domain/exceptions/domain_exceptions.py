"""
Domain Exceptions
"""


class DomainError(Exception):
    """Base class untuk semua exception yang berasal dari domain layer."""


class InvalidEmailError(DomainError):
    """Dilempar saat format email tidak valid."""


class WeakPasswordError(DomainError):
    """Dilempar saat password tidak memenuhi kriteria keamanan minimum."""


class UserAlreadyExistsError(DomainError):
    """Dilempar saat mencoba mendaftar dengan email yang sudah terdaftar."""


class UserNotFoundError(DomainError):
    """Dilempar saat user dengan identifier tertentu tidak ditemukan."""


class InvalidCredentialsError(DomainError):
    """Dilempar saat kombinasi email/password salah saat login."""


class InvalidTokenError(DomainError):
    """Dilempar saat JWT token tidak valid, expired, atau sudah di-revoke."""


class InvalidSymbolError(DomainError):
    """Dilempar saat format stock symbol tidak valid."""


class QuoteNotFoundError(DomainError):
    """Dilempar saat data quote untuk symbol tertentu tidak ditemukan."""


class MarketDataProviderError(DomainError):
    """Dilempar saat terjadi error saat mengambil data dari provider eksternal."""


class HoldingNotFoundError(DomainError):
    """Dilempar saat holding dengan identifier tertentu tidak ditemukan."""


class InvalidQuantityError(DomainError):
    """Dilempar saat quantity holding tidak valid (misalnya negatif atau nol)."""


class UnauthorizedHoldingAccessError(DomainError):
    """Dilempar saat user mencoba mengakses/mengubah holding milik user lain."""


class InvalidOptionParametersError(DomainError):
    """Dilempar saat parameter kontrak opsi tidak valid (misalnya volatility negatif)."""


class WatchlistItemAlreadyExistsError(DomainError):
    """Dilempar saat mencoba menambah symbol yang sudah ada di watchlist user."""


class WatchlistItemNotFoundError(DomainError):
    """Dilempar saat watchlist item dengan identifier tertentu tidak ditemukan."""


class InvalidDateRangeError(DomainError):
    """Dilempar saat rentang tanggal filter tidak valid (mis. from_date > to_date)."""


class EconomicCalendarProviderError(DomainError):
    """Dilempar saat terjadi error mengambil data kalender ekonomi dari provider."""


class NewsProviderError(DomainError):
    """Dilempar saat terjadi error mengambil artikel berita dari provider."""


class InvalidPaginationError(DomainError):
    """Dilempar saat parameter page/page_size tidak valid (mis. <= 0)."""


class StrategyValidationError(DomainError):
    """Dilempar saat StrategyDefinition tidak valid (indicator/operator/period/dst)."""


class StrategyNotFoundError(DomainError):
    """Dilempar saat strategy dengan identifier tertentu tidak ditemukan."""


class UnauthorizedStrategyAccessError(DomainError):
    """Dilempar saat user mencoba mengakses/mengubah strategy milik user lain."""


class FactorValidationError(DomainError):
    """Dilempar saat request Factor Model tidak valid (factor tidak dikenal, payload malformed, dst)."""


class InvalidPriceBarError(DomainError):
    """Dilempar saat satu atau lebih HistoricalPriceBar tidak valid (OHLC rusak, harga negatif, dst)."""


class InvalidPriceSeriesError(DomainError):
    """Dilempar saat deret harga tidak valid untuk kalkulasi return (harga <= 0 untuk log return, dst)."""


class InvalidHistoricalRangeError(DomainError):
    """Dilempar saat rentang tanggal historical data tidak valid (start > end, rentang terlalu besar, dst)."""


class HistoricalDataProviderUnavailableError(DomainError):
    """
    Dilempar saat tidak ada vendor historical data sungguhan yang
    terpasang. Lihat UnavailableHistoricalMarketDataProvider untuk
    penjelasan lengkap -- ini BUKAN error transient, ini adalah status
    jujur bahwa integrasi vendor riil belum ada.
    """


class UnsupportedMarketError(HistoricalDataProviderUnavailableError):
    """
    Dilempar saat symbol termasuk kelas aset/exchange yang SECARA
    EKSPLISIT diketahui sistem (mis. IDX -- lihat MarketSegment) tapi
    TIDAK ADA provider yang dikonfigurasi untuk menyediakan data
    riil-nya (quote/historical/real-time). Subclass dari
    HistoricalDataProviderUnavailableError (jadi tetap mapped ke HTTP
    503 di router) supaya perilakunya identik: tidak pernah mengarang
    data, selalu jujur bahwa data untuk pasar ini belum tersedia --
    lihat brief task "do not fake it, do not simulate it ... expose
    provider capability clearly".
    """


class HistoricalMarketDataProviderError(DomainError):
    """
    Dilempar saat vendor historical data riil (mis. Massive) TERPASANG
    tapi panggilan ke API-nya gagal -- auth invalid, rate limit,
    timeout, network failure, response malformed/tidak terduga, atau
    error sisi vendor. Berbeda dari HistoricalDataProviderUnavailableError
    (yang berarti "tidak ada vendor terpasang sama sekali"), ini berarti
    "vendor terpasang tapi permintaan ini gagal" -- TIDAK PERNAH ditangani
    dengan mengarang data pengganti.
    """


class MLDatasetValidationError(DomainError):
    """
    Dilempar saat dataset harga yang dikirim untuk training/prediksi ML
    tidak valid -- observasi kurang, NaN/Infinity, harga konstan (target
    tidak punya variansi), atau data tidak cukup setelah rolling-window
    warmup dan target shift dibuang. TIDAK PERNAH diam-diam diperbaiki,
    lihat MLDatasetValidationService.
    """


class ModelNotTrainedError(DomainError):
    """
    Dilempar saat GenerateMLSignalUseCase diminta menghasilkan sinyal
    untuk symbol/model_name yang belum pernah dilatih (belum ada
    MLModelRecord tersimpan di MLModelRepository) -- TIDAK PERNAH
    mengembalikan sinyal palsu/default.
    """


class MLWalkForwardRunNotFoundError(DomainError):
    """Dilempar saat MLWalkForwardRun dengan id yang diminta tidak ditemukan."""


class UnauthorizedMLWalkForwardRunAccessError(DomainError):
    """Dilempar saat user mencoba mengakses MLWalkForwardRun milik user lain (IDOR)."""


class MLContextRequiredError(DomainError):
    """
    Dilempar saat StrategyConditionEvaluatorService menemui operand
    ML_SIGNAL/ML_PROBABILITY tapi TIDAK diberi MLStrategyContext --
    TIDAK PERNAH diam-diam dievaluasi sebagai False/None, karena itu
    akan jadi hasil backtest palsu (strategi terlihat "tidak pernah
    entry" padahal sebenarnya konfigurasinya tidak lengkap).
    """


class InvalidPortfolioError(DomainError):
    """
    Dilempar PortfolioMathService untuk input portfolio yang tidak
    valid (returns_matrix kosong/ragged/NaN, weights tidak cocok
    dimensi/tidak berjumlah 1/negatif -- short-selling belum
    didukung). Ditangkap fallback handler DomainError global (400),
    sama seperti InvalidPriceSeriesError.
    """


class InvalidFactorModelError(DomainError):
    """
    Dilempar FactorRegressionService untuk input regresi factor yang
    tidak valid (asset_returns/factor_returns kosong/panjang tidak
    sama/NaN/Infinity, observasi tidak cukup untuk degrees of freedom
    adjusted R², atau design matrix rank-deficient/singular -- factor
    konstan atau kolinear sempurna). Ditangkap fallback handler
    DomainError global (400), sama seperti InvalidPortfolioError.
    """

"""
Core Config: Application Settings
"""

from functools import lru_cache
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_JWT_SECRET_KEYS = {"CHANGE_ME_IN_PRODUCTION", "CHANGE_ME_IN_PRODUCTION_USE_LONG_RANDOM_STRING"}
_MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Konfigurasi aplikasi, diambil dari environment variables atau file .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "QuantEdge API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://quantedge:quantedge@localhost:5432/quantedge_db"
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = "CHANGE_ME_IN_PRODUCTION"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    FINNHUB_API_KEY: str = ""
    FINNHUB_WS_URL: str = "wss://ws.finnhub.io"
    FINNHUB_BASE_URL: str = "https://finnhub.io/api/v1"

    MASSIVE_API_KEY: str = ""
    MASSIVE_BASE_URL: str = "https://api.massive.com"

    # Historical crypto candles SENGAJA tidak lewat Massive/Finnhub --
    # lihat BinanceHistoricalMarketDataProvider docstring: Finnhub
    # /crypto/candle mengembalikan "You don't have access to this
    # resource" pada plan yang terpasang (diverifikasi manual lewat
    # panggilan API riil), dan Massive's X:<BASE>USD adalah venue
    # composite yang BERBEDA dari Binance (sumber live trade/quote
    # crypto QuantEdge) -- itulah akar penyebab selisih harga historis
    # vs live untuk crypto. Binance public REST klines API TIDAK
    # memerlukan API key (endpoint publik market data), jadi tidak ada
    # field *_API_KEY terkait di sini.
    BINANCE_BASE_URL: str = "https://api.binance.com"

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # TTL cache Redis untuk hasil query economic calendar (detik). Data
    # kalender ekonomi jarang berubah dalam skala menit -- 1 jam adalah
    # keseimbangan wajar antara mengurangi beban provider/komputasi dan
    # tetap cukup segar setelah rilis data baru (actual value terisi).
    ECONOMIC_CALENDAR_CACHE_TTL_SECONDS: int = 3600

    # TTL cache Redis untuk hasil query berita (detik). Lebih pendek dari
    # economic calendar karena berita finansial berubah lebih sering --
    # 5 menit tetap secara signifikan mengurangi beban provider tanpa
    # membuat daftar berita terasa basi.
    NEWS_CACHE_TTL_SECONDS: int = 300

    # SMTP untuk mengirim email password reset di production. Kosong secara
    # default -- development tidak memakainya sama sekali (lihat
    # get_email_repository di auth_dependencies.py), hanya dibutuhkan saat
    # APP_ENV bukan "development".
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@quantedge.app"
    SMTP_USE_TLS: bool = True

    # Rate limiting endpoint authentication (P1-3). Lihat
    # app/presentation/dependencies/rate_limit_dependencies.py untuk
    # penjelasan lengkap alasan tiap angka & strategi key per endpoint.
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 300
    RATE_LIMIT_LOGIN_IP_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS: int = 300

    RATE_LIMIT_REGISTER_MAX_ATTEMPTS: int = 10
    RATE_LIMIT_REGISTER_WINDOW_SECONDS: int = 3600

    RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS: int = 3
    RATE_LIMIT_FORGOT_PASSWORD_WINDOW_SECONDS: int = 900
    RATE_LIMIT_FORGOT_PASSWORD_IP_MAX_ATTEMPTS: int = 10
    RATE_LIMIT_FORGOT_PASSWORD_IP_WINDOW_SECONDS: int = 900

    RATE_LIMIT_RESET_PASSWORD_MAX_ATTEMPTS: int = 10
    RATE_LIMIT_RESET_PASSWORD_WINDOW_SECONDS: int = 900

    RATE_LIMIT_CHANGE_PASSWORD_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_CHANGE_PASSWORD_WINDOW_SECONDS: int = 300

    # Rate limiting endpoint compute-heavy (production hardening audit).
    # Lihat app/presentation/dependencies/rate_limit_dependencies.py untuk
    # penjelasan lengkap strategi key & alasan per kategori. Angka DIBEDAKAN
    # per kategori (bukan satu limit global) sesuai biaya komputasi
    # riilnya -- training/walk-forward jauh lebih mahal daripada inference
    # atau read metadata.
    RATE_LIMIT_BACKTEST_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_BACKTEST_WINDOW_SECONDS: int = 60

    RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_ML_TRAIN_WINDOW_SECONDS: int = 300

    RATE_LIMIT_ML_SIGNAL_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_ML_SIGNAL_WINDOW_SECONDS: int = 60

    RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS: int = 3
    RATE_LIMIT_ML_WALK_FORWARD_WINDOW_SECONDS: int = 300

    RATE_LIMIT_ML_MODEL_INFO_MAX_ATTEMPTS: int = 60
    RATE_LIMIT_ML_MODEL_INFO_WINDOW_SECONDS: int = 60

    RATE_LIMIT_HISTORICAL_DATA_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_HISTORICAL_DATA_WINDOW_SECONDS: int = 60

    RATE_LIMIT_CAPM_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_CAPM_WINDOW_SECONDS: int = 60

    RATE_LIMIT_FAMA_FRENCH_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_FAMA_FRENCH_WINDOW_SECONDS: int = 60

    RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_FACTOR_MODEL_WINDOW_SECONDS: int = 60

    # Kategori baru untuk endpoint historical-data VaR/Monte Carlo/Kelly
    # (lihat risk_analytics_dependencies.py/kelly_dependencies.py) --
    # profil biaya SAMA dengan CAPM/Fama-French/Factor Model historical
    # (satu resolusi return series + kalkulasi statistik ringan), jadi
    # angkanya disamakan persis dengan RATE_LIMIT_CAPM_* alih-alih
    # mengarang angka baru.
    RATE_LIMIT_RISK_ANALYTICS_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_RISK_ANALYTICS_WINDOW_SECONDS: int = 60

    RATE_LIMIT_KELLY_MAX_ATTEMPTS: int = 20
    RATE_LIMIT_KELLY_WINDOW_SECONDS: int = 60

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS_ORIGINS (string dipisah koma) menjadi list origin eksplisit."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _validate_jwt_secret_in_non_dev(self) -> "Settings":
        """
        Mencegah aplikasi start di luar environment development dengan
        JWT_SECRET_KEY yang masih nilai default/placeholder atau terlalu pendek --
        token yang ditandatangani dengan secret semacam itu mudah dipalsukan.
        """
        if self.APP_ENV == "development":
            return self

        if self.JWT_SECRET_KEY in _DEFAULT_JWT_SECRET_KEYS:
            raise ValueError(
                f"JWT_SECRET_KEY masih menggunakan nilai default/placeholder di "
                f"APP_ENV='{self.APP_ENV}'. Set JWT_SECRET_KEY ke string acak yang panjang "
                f"dan rahasia sebelum menjalankan di luar development."
            )
        if len(self.JWT_SECRET_KEY) < _MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET_KEY terlalu pendek ({len(self.JWT_SECRET_KEY)} karakter) untuk "
                f"APP_ENV='{self.APP_ENV}'. Gunakan minimal {_MIN_JWT_SECRET_LENGTH} karakter acak."
            )
        return self

    @model_validator(mode="after")
    def _validate_redis_auth_in_non_dev(self) -> "Settings":
        """
        Mencegah aplikasi start di luar environment development dengan
        REDIS_URL yang tidak membawa password -- Redis menyimpan refresh
        token dan password-reset token, jadi koneksi tanpa autentikasi ke
        Redis (mis. kalau REDIS_URL tidak sengaja diarahkan ke instance
        Redis publik yang tidak ter-proteksi) sama bahayanya dengan
        JWT_SECRET_KEY yang lemah.
        """
        if self.APP_ENV == "development":
            return self

        if not urlparse(self.REDIS_URL).password:
            raise ValueError(
                f"REDIS_URL tidak membawa password (format: redis://:<password>@host:port/db) "
                f"untuk APP_ENV='{self.APP_ENV}'. Redis menyimpan refresh token & password-reset "
                f"token -- wajib diautentikasi di luar development."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Mengembalikan instance Settings, di-cache agar tidak dibaca ulang berkali-kali."""
    return Settings()

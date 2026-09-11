"""
Dependency Injection: Rate Limiting untuk Endpoint Authentication

[P1-3] Kebijakan rate limit didokumentasikan eksplisit di sini per
endpoint -- endpoint, key, window, max attempts, dan alasannya. Semua
angka bisa dikonfigurasi lewat environment variable (lihat
app/core/config.py, prefix RATE_LIMIT_*), defaultnya dijelaskan di bawah.

STRATEGI KEY (kenapa tidak IP-only untuk semua endpoint):

- login: DUA lapis pengecekan.
    1. (IP, email) -- melindungi SATU akun target dari brute-force
       password yang datang dari satu sumber. Default 5 percobaan /
       5 menit: cukup longgar untuk typo password wajar, cukup ketat
       untuk membuat brute force password 8+ karakter (kebijakan
       minimum project, lihat auth_schema.py) tidak praktis meski
       Argon2 sudah lambat per-hash.
    2. IP saja (lintas semua email) -- melindungi dari credential
       stuffing/scanning: satu IP mencoba banyak akun berbeda secara
       cepat. Default 20 percobaan / 5 menit: lebih longgar dari limit
       #1 karena satu IP bisa dipakai bersama banyak user sah
       (kantor/NAT/wifi publik).
  Counter naik untuk SETIAP percobaan (berhasil maupun gagal) -- bukan
  cuma yang gagal, supaya logic tetap sederhana dan tidak ada celah
  "selingi percobaan gagal dengan yang berhasil untuk reset counter".

- register: IP saja. Tidak ada "identifier" yang valid untuk membatasi
  sebelum akun dibuat, dan rate-limit berdasarkan email yang DICOBA
  tidak berguna (attacker bisa ganti-ganti email tak terbatas). Default
  10 percobaan / jam: registrasi legit jarang terjadi berkali-kali dari
  IP yang sama dalam sejam, tapi cukup longgar untuk keluarga/tim yang
  daftar dari jaringan sama.

- forgot-password: DUA lapis, sama seperti login (IP+email dan IP saja),
  supaya konsisten dengan reasoning yang sama. Default (IP,email) 3
  percobaan / 15 menit -- window-nya SENGAJA disamakan dengan TTL reset
  token (900 detik, lihat request_password_reset.py) supaya satu
  "siklus" reset password (minta -> reset) punya jendela rate-limit yang
  selaras. (IP saja) 10 percobaan / 15 menit untuk mencegah satu IP
  men-spam banyak email berbeda sekaligus.
  PENTING: response tetap generik (P0) baik email terdaftar/tidak --
  counter naik SEBELUM use case dipanggil, jadi tidak membuka celah
  enumeration baru (lihat enforce_forgot_password_rate_limit).

- reset-password: IP saja. Request tidak membawa email (hanya token),
  jadi tidak ada identifier lain untuk dikombinasikan. Default 10
  percobaan / 15 menit -- ruang token (UUID v4) sudah astronomis besar
  hingga brute force token secara praktis mustahil terlepas dari rate
  limit; ini murni defense-in-depth + mencegah script otomatis
  menghantam endpoint tanpa henti.

- change-password: per user_id (BUKAN per IP) -- endpoint ini sudah
  wajib autentikasi (access token valid), jadi attacker yang bisa
  memanggilnya sudah punya token yang valid/dicuri. Yang dilindungi di
  sini adalah brute-force field `current_password` menggunakan token
  curian tersebut. Default 5 percobaan / 5 menit, sama seperti login.

- refresh & logout: SENGAJA TIDAK diberi rate limit. refresh_token
  adalah secret ber-entropi tinggi (JWT bertanda tangan HS256,
  bukan angka pendek yang bisa ditebak) -- brute-force terhadapnya
  secara komputasi tidak praktis, beda kelas dengan menebak password.
  Membatasi /refresh berisiko mengganggu AuthInterceptor Flutter yang
  auto-refresh token saat 401 (lihat frontend auth_interceptor.dart),
  tanpa manfaat keamanan yang sepadan.

FAIL-OPEN vs FAIL-CLOSED saat Redis tidak reachable:
Rate limiter ini FAIL-OPEN (request tetap diizinkan, lihat
RedisRateLimiter.hit) dengan alasan: hampir seluruh endpoint auth
(login/register/refresh/forgot-password/reset-password) SUDAH 100%
bergantung pada Redis untuk fungsi intinya sendiri (refresh token &
password-reset token disimpan di Redis) -- kalau Redis down, endpoint
itu sudah gagal total dengan atau tanpa rate limiter. Satu-satunya
endpoint yang TIDAK punya dependency Redis sebelumnya adalah
change-password; menambahkan rate limiter fail-CLOSED padanya berarti
satu fitur yang sebelumnya tidak butuh Redis sama sekali jadi ikut mati
total kalau Redis down -- itu memperluas blast radius kegagalan Redis
tanpa alasan kuat. Fail-open dipilih supaya OUTAGE INFRASTRUKTUR
(Redis down) tidak berubah jadi OUTAGE AUTENTIKASI (semua endpoint auth
mati) -- trade off-nya adalah proteksi brute-force sementara hilang
selama Redis down, dicatat sebagai warning log (lihat RedisRateLimiter),
bukan diam-diam diabaikan.
"""

import uuid

from fastapi import Depends, HTTPException, Request, status

from app.core.config import get_settings
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter
from app.presentation.dependencies.current_user_dependency import get_current_user_id

settings = get_settings()


def get_client_ip(request: Request) -> str:
    """
    Ambil IP client langsung dari koneksi TCP (request.client.host).

    SENGAJA tidak membaca header X-Forwarded-For/X-Real-IP: project ini
    saat ini tidak punya reverse proxy/load balancer di depan backend
    (lihat docker-compose.yml -- service `backend` expose port 8000
    langsung ke host, tidak ada Nginx/Traefik di depannya). Mempercayai
    header semacam itu tanpa proxy tepercaya yang men-strip/menimpanya
    akan membuat rate limiter trivial di-bypass (attacker tinggal set
    header itu sendiri ke nilai apa pun/berubah-ubah). Kalau reverse
    proxy ditambahkan nanti, fungsi ini WAJIB diupdate untuk membaca
    header tsb HANYA dari proxy yang dipercaya (validasi source IP
    proxy, bukan asal percaya header).
    """
    if request.client is None:
        return "unknown"
    return request.client.host


async def _enforce(key: str, window_seconds: int, max_attempts: int, redis_client) -> None:
    limiter = RedisRateLimiter(redis_client)
    result = await limiter.hit(key, window_seconds, max_attempts)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Terlalu banyak percobaan. Silakan coba lagi nanti.",
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


async def enforce_login_rate_limit(request: Request, email: str, redis_client) -> None:
    """Dipanggil eksplisit dari dalam endpoint login (butuh email dari body)."""
    ip = get_client_ip(request)
    normalized_email = email.strip().lower()

    await _enforce(
        f"ratelimit:login:{ip}:{normalized_email}",
        settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS,
        settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS,
        redis_client,
    )
    await _enforce(
        f"ratelimit:login:ip:{ip}",
        settings.RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS,
        settings.RATE_LIMIT_LOGIN_IP_MAX_ATTEMPTS,
        redis_client,
    )


async def enforce_forgot_password_rate_limit(request: Request, email: str, redis_client) -> None:
    """
    Dipanggil eksplisit dari dalam endpoint forgot-password SEBELUM use
    case dipanggil -- counter naik identik baik email terdaftar maupun
    tidak, supaya rate limit tidak membuka celah user-enumeration baru
    yang justru baru saja ditutup oleh P0-1.
    """
    ip = get_client_ip(request)
    normalized_email = email.strip().lower()

    await _enforce(
        f"ratelimit:forgot-password:{ip}:{normalized_email}",
        settings.RATE_LIMIT_FORGOT_PASSWORD_WINDOW_SECONDS,
        settings.RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS,
        redis_client,
    )
    await _enforce(
        f"ratelimit:forgot-password:ip:{ip}",
        settings.RATE_LIMIT_FORGOT_PASSWORD_IP_WINDOW_SECONDS,
        settings.RATE_LIMIT_FORGOT_PASSWORD_IP_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_register(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /auth/register -- key IP saja."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:register:ip:{ip}",
        settings.RATE_LIMIT_REGISTER_WINDOW_SECONDS,
        settings.RATE_LIMIT_REGISTER_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_reset_password(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /auth/reset-password -- key IP saja (tidak ada email di body)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:reset-password:ip:{ip}",
        settings.RATE_LIMIT_RESET_PASSWORD_WINDOW_SECONDS,
        settings.RATE_LIMIT_RESET_PASSWORD_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_change_password(
    user_id: uuid.UUID = Depends(get_current_user_id),
    redis_client=Depends(get_redis_client),
) -> uuid.UUID:
    """
    Dependency untuk POST /auth/change-password -- key user_id (bukan IP),
    dan menggantikan Depends(get_current_user_id) langsung di endpoint
    (dependency ini membungkusnya, hasil get_current_user_id di-cache
    oleh FastAPI per-request sehingga JWT hanya didecode sekali). Kalau
    token tidak valid, get_current_user_id melempar 401 duluan --
    request dengan token invalid TIDAK ikut memakan kuota rate limit.
    """
    await _enforce(
        f"ratelimit:change-password:user:{user_id}",
        settings.RATE_LIMIT_CHANGE_PASSWORD_WINDOW_SECONDS,
        settings.RATE_LIMIT_CHANGE_PASSWORD_MAX_ATTEMPTS,
        redis_client,
    )
    return user_id


# ---------------------------------------------------------------------------
# Rate limiting endpoint compute-heavy (production hardening audit)
#
# STRATEGI KEY: IP untuk endpoint yang TIDAK butuh JWT (backtest/run,
# ML train/signal/walk-forward/model-info, historical data, CAPM,
# Fama-French raw & historical -- semuanya publik, konsisten dengan
# desain awalnya, lihat docstring masing-masing endpoint), user_id untuk
# endpoint yang SUDAH WAJIB JWT (Factor Model /analyze, POST
# /ml/backtest/walk-forward/runs). TIDAK PERNAH membaca identitas dari
# header yang bisa dipalsukan caller (lihat get_client_ip di atas --
# X-Forwarded-For sengaja tidak dipercaya, sama seperti rate limit auth).
#
# KATEGORI TERPISAH (bukan satu limit global) karena biaya komputasi
# sangat berbeda antar endpoint -- lihat app/core/config.py untuk angka
# & alasan tiap kategori:
# - ml-train: paling mahal per-request (fit XGBoost sekali) -- mencakup
#   POST /ml/train DAN POST /ml/predict-direction (endpoint lama yang
#   juga melatih model dari nol, kelas biaya yang sama).
# - ml-signal: HANYA inference dari model yang sudah tersimpan (tidak
#   retrain), jauh lebih murah -- limit lebih longgar.
# - ml-walk-forward: PALING mahal (retrain berkali-kali dalam satu
#   request, ditambah fetch historis ke Massive) -- limit paling ketat,
#   mencakup POST /ml/backtest/walk-forward (publik, key IP) DAN POST
#   /ml/backtest/walk-forward/runs (wajib JWT, key user_id) karena
#   endpoint kedua memanggil komputasi walk-forward yang SAMA lalu
#   menyimpan hasilnya -- bukan operasi baca/tulis murah.
# - ml-model-info: GET /ml/models & GET /ml/models/{symbol}/{model_name}
#   -- baca metadata saja, limit paling longgar (proteksi dasar dari
#   scraping, bukan proteksi komputasi).
# - historical-data: GET /market-data/historical -- limit SENGAJA
#   konservatif supaya user (bahkan tanpa akun) tidak bisa menghabiskan
#   kuota Massive secara tidak sengaja lewat aplikasi ini; cache-aside
#   (lihat GetHistoricalMarketDataUseCase) sudah mengurangi panggilan
#   vendor untuk rentang yang berulang, limit ini proteksi lapisan
#   berikutnya untuk rentang/symbol yang selalu baru.
# - capm / fama-french / factor-model: sama-sama memicu resolusi return
#   series historis (lewat GetReturnSeriesUseCase, infra yang sama
#   dengan historical-data) ditambah kalkulasi statistik ringan -- limit
#   moderat, sama untuk ketiganya.
#
# FAIL-OPEN (bukan fail-closed) -- MENGIKUTI konvensi rate limit auth di
# atas (RedisRateLimiter.hit selalu fail-open, satu mekanisme yang sama
# dipakai di sini). Beda dengan endpoint auth, endpoint-endpoint di
# bawah ini TIDAK bergantung pada Redis untuk fungsi intinya sama sekali
# (backtest/ML/CAPM/dst dihitung langsung, tidak pernah baca/tulis
# Redis) -- rate limit ini murni defense-in-depth terhadap
# abuse/resource-exhaustion, BUKAN jaminan keamanan inti seperti
# proteksi brute-force login. Fail-closed di sini berarti SATU outage
# infrastruktur (Redis down) mematikan SELURUH fitur kuantitatif
# aplikasi (backtest, ML, CAPM, dst) -- blast radius yang jauh lebih
# besar daripada manfaat proteksinya. Fail-open mempertahankan
# konsistensi mekanisme dengan rate limit auth yang sudah ada, dan
# kegagalan tetap dicatat sebagai warning log (lihat RedisRateLimiter),
# bukan diam-diam diabaikan.
# ---------------------------------------------------------------------------


async def rate_limit_backtest(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /backtest/run -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:backtest:ip:{ip}",
        settings.RATE_LIMIT_BACKTEST_WINDOW_SECONDS,
        settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_ml_train(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /ml/train & POST /ml/predict-direction -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:ml-train:ip:{ip}",
        settings.RATE_LIMIT_ML_TRAIN_WINDOW_SECONDS,
        settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_ml_signal(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /ml/signal -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:ml-signal:ip:{ip}",
        settings.RATE_LIMIT_ML_SIGNAL_WINDOW_SECONDS,
        settings.RATE_LIMIT_ML_SIGNAL_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_ml_model_info(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk GET /ml/models & GET /ml/models/{symbol}/{model_name} -- key IP."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:ml-model-info:ip:{ip}",
        settings.RATE_LIMIT_ML_MODEL_INFO_WINDOW_SECONDS,
        settings.RATE_LIMIT_ML_MODEL_INFO_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_ml_walk_forward(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /ml/backtest/walk-forward -- key IP (endpoint publik, stateless)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:ml-walk-forward:ip:{ip}",
        settings.RATE_LIMIT_ML_WALK_FORWARD_WINDOW_SECONDS,
        settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_ml_walk_forward_save(
    user_id: uuid.UUID = Depends(get_current_user_id),
    redis_client=Depends(get_redis_client),
) -> uuid.UUID:
    """
    Dependency untuk POST /ml/backtest/walk-forward/runs -- key user_id
    (endpoint ini wajib JWT, berbeda dari versi stateless-nya di atas),
    menggantikan Depends(get_current_user_id) langsung di endpoint
    (pola yang sama dengan rate_limit_change_password). Kategori limit
    SAMA (RATE_LIMIT_ML_WALK_FORWARD_*) karena komputasi yang dipicu
    identik -- endpoint ini memanggil walk-forward yang sama lalu
    menyimpan hasilnya.
    """
    await _enforce(
        f"ratelimit:ml-walk-forward:user:{user_id}",
        settings.RATE_LIMIT_ML_WALK_FORWARD_WINDOW_SECONDS,
        settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS,
        redis_client,
    )
    return user_id


async def rate_limit_historical_data(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk GET /market-data/historical -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:historical-data:ip:{ip}",
        settings.RATE_LIMIT_HISTORICAL_DATA_WINDOW_SECONDS,
        settings.RATE_LIMIT_HISTORICAL_DATA_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_capm(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /portfolio-theory/capm & /capm/historical -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:capm:ip:{ip}",
        settings.RATE_LIMIT_CAPM_WINDOW_SECONDS,
        settings.RATE_LIMIT_CAPM_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_fama_french(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /fama-french/estimate & /estimate/historical -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:fama-french:ip:{ip}",
        settings.RATE_LIMIT_FAMA_FRENCH_WINDOW_SECONDS,
        settings.RATE_LIMIT_FAMA_FRENCH_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_factor_model(
    user_id: uuid.UUID = Depends(get_current_user_id),
    redis_client=Depends(get_redis_client),
) -> uuid.UUID:
    """
    Dependency untuk POST /factors/analyze -- key user_id (endpoint ini
    sudah wajib JWT), menggantikan Depends(get_current_user_id) langsung
    di endpoint (pola yang sama dengan rate_limit_change_password).
    """
    await _enforce(
        f"ratelimit:factor-model:user:{user_id}",
        settings.RATE_LIMIT_FACTOR_MODEL_WINDOW_SECONDS,
        settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS,
        redis_client,
    )
    return user_id


async def rate_limit_risk_analytics(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /risk/var/historical & /risk/monte-carlo/historical -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:risk-analytics:ip:{ip}",
        settings.RATE_LIMIT_RISK_ANALYTICS_WINDOW_SECONDS,
        settings.RATE_LIMIT_RISK_ANALYTICS_MAX_ATTEMPTS,
        redis_client,
    )


async def rate_limit_kelly(request: Request, redis_client=Depends(get_redis_client)) -> None:
    """Dependency untuk POST /kelly/historical -- key IP (endpoint publik)."""
    ip = get_client_ip(request)
    await _enforce(
        f"ratelimit:kelly:ip:{ip}",
        settings.RATE_LIMIT_KELLY_WINDOW_SECONDS,
        settings.RATE_LIMIT_KELLY_MAX_ATTEMPTS,
        redis_client,
    )

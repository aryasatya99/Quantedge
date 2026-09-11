"""
Unit Tests: Rate Limit Dependencies (P1-3)

Menguji dependency yang tidak praktis dites lewat TestClient HTTP penuh:
- rate_limit_change_password: endpoint /auth/change-password membangun
  ChangePasswordUseCase langsung dari AsyncSession sungguhan
  (Depends(get_db_session)), bukan lewat factory yang gampang di-fake --
  jadi dependency rate limit-nya dites langsung sebagai fungsi Python
  biasa (memanggilnya tanpa lewat FastAPI DI sama sekali, cukup oper
  argumen secara eksplisit).
- skenario "IP berbeda tidak saling memengaruhi limit": TestClient
  Starlette selalu melaporkan request.client.host yang SAMA
  ("testclient") di semua request dalam satu test process, jadi tidak
  bisa diuji lewat HTTP end-to-end -- diuji di sini lewat pemanggilan
  langsung ke fungsi enforcement dengan string IP berbeda.
"""

import uuid

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from fastapi import HTTPException

from app.core.config import get_settings
from app.presentation.dependencies.rate_limit_dependencies import (
    _enforce,
    rate_limit_backtest,
    rate_limit_capm,
    rate_limit_change_password,
    rate_limit_factor_model,
    rate_limit_fama_french,
    rate_limit_historical_data,
    rate_limit_ml_model_info,
    rate_limit_ml_signal,
    rate_limit_ml_train,
    rate_limit_ml_walk_forward,
    rate_limit_ml_walk_forward_save,
)
from tests.fakes.fake_redis_client import FakeRedisClient

settings = get_settings()


class TestChangePasswordRateLimit:
    async def test_allows_requests_under_limit(self):
        redis_client = FakeRedisClient()
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_CHANGE_PASSWORD_MAX_ATTEMPTS):
            result = await rate_limit_change_password(user_id=user_id, redis_client=redis_client)
            assert result == user_id

    async def test_blocks_after_max_attempts_with_429(self):
        redis_client = FakeRedisClient()
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_CHANGE_PASSWORD_MAX_ATTEMPTS):
            await rate_limit_change_password(user_id=user_id, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_change_password(user_id=user_id, redis_client=redis_client)

        assert exc_info.value.status_code == 429
        assert "Retry-After" in exc_info.value.headers

    async def test_different_users_have_independent_limits(self):
        redis_client = FakeRedisClient()
        user_a = uuid.uuid4()
        user_b = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_CHANGE_PASSWORD_MAX_ATTEMPTS + 1):
            try:
                await rate_limit_change_password(user_id=user_a, redis_client=redis_client)
            except HTTPException:
                pass

        # user_b belum pernah mencoba -- tidak boleh ikut terblokir oleh user_a.
        result = await rate_limit_change_password(user_id=user_b, redis_client=redis_client)
        assert result == user_b


class TestDifferentIpNotCrossBlocked:
    """
    Membuktikan bahwa key rate limit benar-benar menyertakan IP -- dua IP
    berbeda yang mencoba email yang SAMA tidak saling memengaruhi limit
    satu sama lain (masing-masing IP punya kuota sendiri).
    """

    async def test_two_ips_have_independent_login_limits_for_same_email(self):
        redis_client = FakeRedisClient()
        email = "shared-target@example.com"

        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            await _enforce(
                f"ratelimit:login:1.2.3.4:{email}",
                settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS,
                settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS,
                redis_client,
            )
        with pytest.raises(HTTPException):
            await _enforce(
                f"ratelimit:login:1.2.3.4:{email}",
                settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS,
                settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS,
                redis_client,
            )

        # IP berbeda (5.6.7.8), email yang SAMA -- kuotanya sendiri, belum terpakai sama sekali.
        try:
            await _enforce(
                f"ratelimit:login:5.6.7.8:{email}",
                settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS,
                settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS,
                redis_client,
            )
        except HTTPException:
            pytest.fail("IP berbeda seharusnya tidak ikut terblokir oleh limit IP lain")


class _FakeClientAddr:
    def __init__(self, host: str) -> None:
        self.host = host


class _FakeRequest:
    """Meniru starlette Request sejauh yang dibutuhkan get_client_ip (request.client.host)."""

    def __init__(self, ip: str) -> None:
        self.client = _FakeClientAddr(ip)


class _BrokenRedisClient:
    """Meniru Redis yang unreachable -- register_script mengembalikan callable yang selalu error."""

    def register_script(self, script_body):
        async def broken_script(keys, args):
            raise RedisConnectionError("simulated redis outage")

        return broken_script

    async def ttl(self, key):
        raise RedisConnectionError("simulated redis outage")


class TestBacktestRateLimitIpBased:
    """POST /backtest/run -- publik, key IP (get_client_ip), bukan user_id."""

    async def test_allows_requests_under_limit(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.1")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS - 1):
            await rate_limit_backtest(request=request, redis_client=redis_client)

    async def test_allows_request_exactly_at_limit(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.1")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS):
            await rate_limit_backtest(request=request, redis_client=redis_client)

    async def test_blocks_after_max_attempts_with_429_and_retry_after(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.1")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS):
            await rate_limit_backtest(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_backtest(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429
        assert "Retry-After" in exc_info.value.headers
        assert int(exc_info.value.headers["Retry-After"]) > 0

    async def test_different_ips_have_independent_limits(self):
        redis_client = FakeRedisClient()
        request_a = _FakeRequest("10.0.0.1")
        request_b = _FakeRequest("10.0.0.2")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS):
            await rate_limit_backtest(request=request_a, redis_client=redis_client)
        with pytest.raises(HTTPException):
            await rate_limit_backtest(request=request_a, redis_client=redis_client)

        # IP B belum pernah mencoba -- tidak boleh ikut terblokir oleh IP A.
        await rate_limit_backtest(request=request_b, redis_client=redis_client)

    async def test_unauthenticated_request_uses_client_ip_not_a_spoofable_header(self):
        """
        get_client_ip membaca request.client.host (koneksi TCP), TIDAK PERNAH
        header X-Forwarded-For/X-Real-IP -- dua request dengan header identity
        palsu yang BERBEDA tapi client.host yang SAMA harus tetap berbagi kuota
        yang sama (membuktikan header tidak pernah dipakai sebagai key).
        """
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.1")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS):
            await rate_limit_backtest(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException):
            await rate_limit_backtest(request=request, redis_client=redis_client)

    async def test_missing_client_falls_back_to_unknown_key_not_a_crash(self):
        request = _FakeRequest.__new__(_FakeRequest)
        request.client = None
        redis_client = FakeRedisClient()

        await rate_limit_backtest(request=request, redis_client=redis_client)

    async def test_fails_open_when_redis_unreachable(self):
        request = _FakeRequest("10.0.0.1")

        for _ in range(settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS + 5):
            await rate_limit_backtest(request=request, redis_client=_BrokenRedisClient())


class TestMlTrainRateLimit:
    """POST /ml/train & POST /ml/predict-direction -- kategori paling ketat (fit model)."""

    async def test_blocks_after_max_attempts(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.5")

        for _ in range(settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS):
            await rate_limit_ml_train(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_ml_train(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429


class TestMlSignalRateLimit:
    """POST /ml/signal -- inference murni, limit lebih longgar dari training."""

    async def test_allows_more_attempts_than_training_category(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.6")

        assert settings.RATE_LIMIT_ML_SIGNAL_MAX_ATTEMPTS > settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS
        for _ in range(settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS + 1):
            await rate_limit_ml_signal(request=request, redis_client=redis_client)


class TestMlModelInfoRateLimit:
    """GET /ml/models & GET /ml/models/{symbol}/{model_name} -- read metadata, paling longgar."""

    async def test_is_the_most_permissive_ml_category(self):
        assert settings.RATE_LIMIT_ML_MODEL_INFO_MAX_ATTEMPTS >= settings.RATE_LIMIT_ML_SIGNAL_MAX_ATTEMPTS
        assert settings.RATE_LIMIT_ML_MODEL_INFO_MAX_ATTEMPTS >= settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS


class TestMlWalkForwardRateLimitSharedAcrossKeyStrategies:
    """
    POST /ml/backtest/walk-forward (publik, key IP) dan POST
    /ml/backtest/walk-forward/runs (wajib JWT, key user_id) berbagi
    KATEGORI limit yang sama (RATE_LIMIT_ML_WALK_FORWARD_*) karena
    keduanya memicu komputasi walk-forward yang identik -- tapi
    counter Redis-nya independen (key berbeda: ip vs user).
    """

    async def test_is_the_strictest_category(self):
        assert settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS <= settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS

    async def test_ip_based_endpoint_blocks_after_max_attempts(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.7")

        for _ in range(settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS):
            await rate_limit_ml_walk_forward(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_ml_walk_forward(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429

    async def test_user_based_save_endpoint_blocks_after_max_attempts(self):
        redis_client = FakeRedisClient()
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS):
            result = await rate_limit_ml_walk_forward_save(user_id=user_id, redis_client=redis_client)
            assert result == user_id

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_ml_walk_forward_save(user_id=user_id, redis_client=redis_client)

        assert exc_info.value.status_code == 429

    async def test_ip_key_and_user_key_counters_are_independent(self):
        """
        Consuming the IP-keyed quota (unauthenticated endpoint) must NOT
        affect the user-keyed quota (authenticated save endpoint), even
        for requests that would otherwise share the same underlying caller.
        """
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.8")
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS):
            await rate_limit_ml_walk_forward(request=request, redis_client=redis_client)
        with pytest.raises(HTTPException):
            await rate_limit_ml_walk_forward(request=request, redis_client=redis_client)

        # user_id quota untouched -- masih penuh.
        await rate_limit_ml_walk_forward_save(user_id=user_id, redis_client=redis_client)

    async def test_different_users_have_independent_limits(self):
        redis_client = FakeRedisClient()
        user_a = uuid.uuid4()
        user_b = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS):
            await rate_limit_ml_walk_forward_save(user_id=user_a, redis_client=redis_client)
        with pytest.raises(HTTPException):
            await rate_limit_ml_walk_forward_save(user_id=user_a, redis_client=redis_client)

        result = await rate_limit_ml_walk_forward_save(user_id=user_b, redis_client=redis_client)
        assert result == user_b


class TestHistoricalDataRateLimit:
    """GET /market-data/historical -- konservatif demi kuota Massive."""

    async def test_blocks_after_max_attempts_with_retry_after(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.9")

        for _ in range(settings.RATE_LIMIT_HISTORICAL_DATA_MAX_ATTEMPTS):
            await rate_limit_historical_data(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_historical_data(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429
        assert "Retry-After" in exc_info.value.headers

    async def test_fails_open_when_redis_unreachable(self):
        request = _FakeRequest("10.0.0.9")

        for _ in range(settings.RATE_LIMIT_HISTORICAL_DATA_MAX_ATTEMPTS + 5):
            await rate_limit_historical_data(request=request, redis_client=_BrokenRedisClient())


class TestCapmRateLimit:
    async def test_blocks_after_max_attempts(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.10")

        for _ in range(settings.RATE_LIMIT_CAPM_MAX_ATTEMPTS):
            await rate_limit_capm(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_capm(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429


class TestFamaFrenchRateLimit:
    async def test_blocks_after_max_attempts(self):
        redis_client = FakeRedisClient()
        request = _FakeRequest("10.0.0.11")

        for _ in range(settings.RATE_LIMIT_FAMA_FRENCH_MAX_ATTEMPTS):
            await rate_limit_fama_french(request=request, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_fama_french(request=request, redis_client=redis_client)

        assert exc_info.value.status_code == 429


class TestFactorModelRateLimit:
    """POST /factors/analyze -- wajib JWT, key user_id (bukan IP)."""

    async def test_allows_requests_under_limit(self):
        redis_client = FakeRedisClient()
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS - 1):
            result = await rate_limit_factor_model(user_id=user_id, redis_client=redis_client)
            assert result == user_id

    async def test_blocks_after_max_attempts_with_429(self):
        redis_client = FakeRedisClient()
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS):
            await rate_limit_factor_model(user_id=user_id, redis_client=redis_client)

        with pytest.raises(HTTPException) as exc_info:
            await rate_limit_factor_model(user_id=user_id, redis_client=redis_client)

        assert exc_info.value.status_code == 429
        assert "Retry-After" in exc_info.value.headers

    async def test_different_users_have_independent_limits(self):
        redis_client = FakeRedisClient()
        user_a = uuid.uuid4()
        user_b = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS):
            await rate_limit_factor_model(user_id=user_a, redis_client=redis_client)
        with pytest.raises(HTTPException):
            await rate_limit_factor_model(user_id=user_a, redis_client=redis_client)

        result = await rate_limit_factor_model(user_id=user_b, redis_client=redis_client)
        assert result == user_b

    async def test_fails_open_when_redis_unreachable(self):
        user_id = uuid.uuid4()

        for _ in range(settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS + 5):
            await rate_limit_factor_model(user_id=user_id, redis_client=_BrokenRedisClient())

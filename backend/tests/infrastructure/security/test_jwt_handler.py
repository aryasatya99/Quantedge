"""
Unit Tests: JWTHandler

Memverifikasi pembuatan & validasi access/refresh token, termasuk
kasus keamanan penting: token expired, signature dipalsukan, dan
tipe token tertukar (access dipakai sebagai refresh atau sebaliknya).
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import get_settings
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.infrastructure.security.jwt_handler import JWTHandler


@pytest.fixture
def handler() -> JWTHandler:
    return JWTHandler()


@pytest.fixture
def user_id() -> uuid.UUID:
    return uuid.uuid4()


class TestCreateAccessToken:
    def test_creates_decodable_token_with_correct_subject(self, handler, user_id):
        token = handler.create_access_token(user_id)
        payload = handler.decode_token(token, expected_type="access")

        assert payload["sub"] == str(user_id)
        assert payload["type"] == "access"

    def test_rejecting_access_token_as_refresh(self, handler, user_id):
        token = handler.create_access_token(user_id)

        with pytest.raises(InvalidTokenError):
            handler.decode_token(token, expected_type="refresh")


class TestCreateRefreshToken:
    def test_creates_decodable_token_with_jti(self, handler, user_id):
        token, jti, expire_at = handler.create_refresh_token(user_id)
        payload = handler.decode_token(token, expected_type="refresh")

        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"
        assert payload["jti"] == jti
        assert expire_at > datetime.now(timezone.utc)

    def test_rejecting_refresh_token_as_access(self, handler, user_id):
        token, _jti, _expire_at = handler.create_refresh_token(user_id)

        with pytest.raises(InvalidTokenError):
            handler.decode_token(token, expected_type="access")

    def test_each_refresh_token_has_unique_jti(self, handler, user_id):
        _token1, jti1, _ = handler.create_refresh_token(user_id)
        _token2, jti2, _ = handler.create_refresh_token(user_id)

        assert jti1 != jti2


class TestDecodeTokenSecurity:
    def test_garbage_token_raises_invalid_token_error(self, handler):
        with pytest.raises(InvalidTokenError):
            handler.decode_token("not.a.valid.jwt", expected_type="access")

    def test_expired_token_raises_invalid_token_error(self, handler, user_id):
        settings = get_settings()
        expired_payload = {
            "sub": str(user_id),
            "type": "access",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            "iat": datetime.now(timezone.utc) - timedelta(minutes=31),
        }
        expired_token = jwt.encode(
            expired_payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
        )

        with pytest.raises(InvalidTokenError):
            handler.decode_token(expired_token, expected_type="access")

    def test_token_signed_with_wrong_secret_is_rejected(self, handler, user_id):
        settings = get_settings()
        forged_payload = {
            "sub": str(user_id),
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
            "iat": datetime.now(timezone.utc),
        }
        forged_token = jwt.encode(
            forged_payload, "a-completely-different-secret", algorithm=settings.JWT_ALGORITHM
        )

        with pytest.raises(InvalidTokenError):
            handler.decode_token(forged_token, expected_type="access")

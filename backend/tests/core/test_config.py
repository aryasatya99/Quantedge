"""
Unit Tests: Settings (app/core/config.py)

Fokus utama: validator yang mencegah aplikasi start di luar environment
development dengan JWT_SECRET_KEY yang masih default/placeholder atau
terlalu pendek untuk aman dipakai menandatangani token.
"""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


class TestJwtSecretValidationInDevelopment:
    def test_default_secret_is_allowed_in_development(self):
        settings = Settings(APP_ENV="development", JWT_SECRET_KEY="CHANGE_ME_IN_PRODUCTION")
        assert settings.JWT_SECRET_KEY == "CHANGE_ME_IN_PRODUCTION"

    def test_short_secret_is_allowed_in_development(self):
        settings = Settings(APP_ENV="development", JWT_SECRET_KEY="short")
        assert settings.JWT_SECRET_KEY == "short"


class TestJwtSecretValidationOutsideDevelopment:
    @pytest.mark.parametrize("app_env", ["production", "staging"])
    def test_default_secret_is_rejected(self, app_env):
        with pytest.raises(ValidationError):
            Settings(APP_ENV=app_env, JWT_SECRET_KEY="CHANGE_ME_IN_PRODUCTION")

    @pytest.mark.parametrize("app_env", ["production", "staging"])
    def test_placeholder_secret_from_env_example_is_rejected(self, app_env):
        with pytest.raises(ValidationError):
            Settings(
                APP_ENV=app_env,
                JWT_SECRET_KEY="CHANGE_ME_IN_PRODUCTION_USE_LONG_RANDOM_STRING",
            )

    def test_short_secret_is_rejected_in_production(self):
        with pytest.raises(ValidationError):
            Settings(APP_ENV="production", JWT_SECRET_KEY="too-short")

    def test_long_random_secret_is_accepted_in_production(self):
        settings = Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a" * 40,
            REDIS_URL="redis://:strong-redis-password@redis:6379/0",
        )
        assert settings.JWT_SECRET_KEY == "a" * 40


class TestRedisAuthValidationInDevelopment:
    def test_unauthenticated_redis_url_is_allowed_in_development(self):
        settings = Settings(APP_ENV="development", REDIS_URL="redis://localhost:6379/0")
        assert settings.REDIS_URL == "redis://localhost:6379/0"


class TestRedisAuthValidationOutsideDevelopment:
    _STRONG_JWT_SECRET = "a" * 40

    @pytest.mark.parametrize("app_env", ["production", "staging"])
    def test_redis_url_without_password_is_rejected(self, app_env):
        with pytest.raises(ValidationError):
            Settings(
                APP_ENV=app_env,
                JWT_SECRET_KEY=self._STRONG_JWT_SECRET,
                REDIS_URL="redis://redis:6379/0",
            )

    def test_redis_url_with_host_but_no_credentials_is_rejected(self):
        with pytest.raises(ValidationError):
            Settings(
                APP_ENV="production",
                JWT_SECRET_KEY=self._STRONG_JWT_SECRET,
                REDIS_URL="redis://some-public-redis-host:6379/0",
            )

    def test_redis_url_with_password_is_accepted(self):
        settings = Settings(
            APP_ENV="production",
            JWT_SECRET_KEY=self._STRONG_JWT_SECRET,
            REDIS_URL="redis://:strong-redis-password@redis:6379/0",
        )
        assert settings.REDIS_URL == "redis://:strong-redis-password@redis:6379/0"


class TestCorsOriginsList:
    def test_parses_comma_separated_origins(self):
        settings = Settings(CORS_ORIGINS="http://a.com,http://b.com")
        assert settings.cors_origins_list == ["http://a.com", "http://b.com"]

    def test_strips_whitespace_and_drops_empty_entries(self):
        settings = Settings(CORS_ORIGINS=" http://a.com , , http://b.com ")
        assert settings.cors_origins_list == ["http://a.com", "http://b.com"]

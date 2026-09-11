"""
Dependency Injection: Auth Use Cases

File ini merangkai (wire) semua service infrastructure menjadi use case
yang siap dipakai oleh router, lewat FastAPI Depends(). Ini adalah
"Composition Root" untuk fitur Authentication -- satu-satunya tempat
di mana implementasi konkret (PostgreSQLUserRepository, dst) benar-benar
dirangkai bersama use case.
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.logout_user import LogoutUseCase
from app.application.use_cases.refresh_token import RefreshTokenUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.request_password_reset import RequestPasswordResetUseCase
from app.application.use_cases.reset_password import ResetPasswordUseCase
from app.core.config import get_settings
from app.domain.repositories.email_repository import EmailRepository
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.database.session import get_db_session
from app.infrastructure.email.console_email_repository import ConsoleEmailRepository
from app.infrastructure.email.smtp_email_repository import SMTPEmailRepository
from app.infrastructure.repositories.postgres_user_repository import PostgreSQLUserRepository
from app.infrastructure.repositories.redis_refresh_token_repository import RedisRefreshTokenRepository
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher

settings = get_settings()
_REFRESH_TTL_SECONDS = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600


async def get_register_use_case(
    session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis_client),
) -> RegisterUserUseCase:
    """Menyediakan RegisterUserUseCase dengan seluruh dependency-nya."""
    return RegisterUserUseCase(
        user_repository=PostgreSQLUserRepository(session),
        refresh_token_repository=RedisRefreshTokenRepository(redis_client),
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=_REFRESH_TTL_SECONDS,
    )


async def get_login_use_case(
    session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis_client),
) -> LoginUseCase:
    """Menyediakan LoginUseCase dengan seluruh dependency-nya."""
    return LoginUseCase(
        user_repository=PostgreSQLUserRepository(session),
        refresh_token_repository=RedisRefreshTokenRepository(redis_client),
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=_REFRESH_TTL_SECONDS,
    )


async def get_refresh_token_use_case(
    session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis_client),
) -> RefreshTokenUseCase:
    """Menyediakan RefreshTokenUseCase dengan seluruh dependency-nya."""
    return RefreshTokenUseCase(
        user_repository=PostgreSQLUserRepository(session),
        refresh_token_repository=RedisRefreshTokenRepository(redis_client),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=_REFRESH_TTL_SECONDS,
    )


async def get_logout_use_case(
    redis_client=Depends(get_redis_client),
) -> LogoutUseCase:
    """Menyediakan LogoutUseCase dengan seluruh dependency-nya."""
    return LogoutUseCase(
        refresh_token_repository=RedisRefreshTokenRepository(redis_client),
        jwt_handler=JWTHandler(),
    )


def get_email_repository() -> EmailRepository:
    """
    Menyediakan implementasi EmailRepository sesuai environment.

    Development: ConsoleEmailRepository -- token ditulis ke log lokal,
    tidak pernah dikirim/dikembalikan lewat channel yang bisa diakses
    caller HTTP. Selain development: SMTPEmailRepository sungguhan,
    dikonfigurasi lewat environment variable (lihat .env.example).
    """
    if settings.APP_ENV == "development":
        return ConsoleEmailRepository()
    return SMTPEmailRepository(
        host=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        username=settings.SMTP_USERNAME,
        password=settings.SMTP_PASSWORD,
        from_email=settings.SMTP_FROM_EMAIL,
        use_tls=settings.SMTP_USE_TLS,
    )


async def get_request_password_reset_use_case(
    session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis_client),
    email_repository: EmailRepository = Depends(get_email_repository),
) -> RequestPasswordResetUseCase:
    """Menyediakan RequestPasswordResetUseCase dengan seluruh dependency-nya."""
    return RequestPasswordResetUseCase(
        user_repository=PostgreSQLUserRepository(session),
        redis_client=redis_client,
        email_repository=email_repository,
    )


async def get_reset_password_use_case(
    session: AsyncSession = Depends(get_db_session),
    redis_client=Depends(get_redis_client),
) -> ResetPasswordUseCase:
    """Menyediakan ResetPasswordUseCase dengan seluruh dependency-nya."""
    return ResetPasswordUseCase(
        user_repository=PostgreSQLUserRepository(session),
        password_hasher=PasswordHasher(),
        redis_client=redis_client,
    )

"""
Presentation Layer: Auth Router

Endpoint REST API untuk Authentication: register, login, refresh, logout.

Setiap endpoint mengikuti pola yang sama:
1. Terima request (divalidasi otomatis oleh Pydantic schema)
2. Konversi ke DTO application layer
3. Panggil use case
4. Tangani domain exception -> HTTP exception yang sesuai
5. Konversi hasil use case ke response schema
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.dto.auth_dto import LoginInput, RefreshTokenInput, RegisterUserInput
from app.application.dto.change_password_dto import ChangePasswordInput
from app.application.dto.password_reset_dto import RequestPasswordResetInput
from app.application.use_cases.change_password import ChangePasswordUseCase
from app.application.use_cases.request_password_reset import RequestPasswordResetUseCase
from app.application.use_cases.reset_password import ResetPasswordUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.logout_user import LogoutUseCase
from app.application.use_cases.refresh_token import RefreshTokenUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.exceptions.domain_exceptions import (
    InvalidCredentialsError,
    InvalidEmailError,
    InvalidTokenError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_user_repository import PostgreSQLUserRepository
from app.infrastructure.security.password_hasher import PasswordHasher
from app.presentation.dependencies.auth_dependencies import (
    get_login_use_case,
    get_logout_use_case,
    get_refresh_token_use_case,
    get_register_use_case,
    get_request_password_reset_use_case,
    get_reset_password_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import (
    enforce_forgot_password_rate_limit,
    enforce_login_rate_limit,
    rate_limit_change_password,
    rate_limit_register,
    rate_limit_reset_password,
)
from app.presentation.schemas.auth_schema import (
    AuthResponseSchema,
    ChangePasswordRequestSchema,
    LoginRequestSchema,
    MessageResponseSchema,
    RefreshRequestSchema,
    RefreshResponseSchema,
    RegisterRequestSchema,
    RequestPasswordResetRequestSchema,
    ResetPasswordRequestSchema,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponseSchema, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequestSchema,
    use_case: RegisterUserUseCase = Depends(get_register_use_case),
    _rate_limit: None = Depends(rate_limit_register),
) -> AuthResponseSchema:
    """Mendaftarkan user baru dan mengembalikan token pair."""
    try:
        result = await use_case.execute(
            RegisterUserInput(
                email=request.email,
                password=request.password,
                full_name=request.full_name,
            )
        )
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except InvalidEmailError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return AuthResponseSchema(
        user_id=result.user_id,
        email=result.email,
        full_name=result.full_name,
        access_token=result.access_token,
        refresh_token=result.refresh_token,
    )


@router.post("/login", response_model=AuthResponseSchema)
async def login(
    http_request: Request,
    request: LoginRequestSchema,
    use_case: LoginUseCase = Depends(get_login_use_case),
    redis_client=Depends(get_redis_client),
) -> AuthResponseSchema:
    """Login dengan email & password, mengembalikan token pair."""
    await enforce_login_rate_limit(http_request, request.email, redis_client)
    try:
        result = await use_case.execute(
            LoginInput(email=request.email, password=request.password)
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except InvalidEmailError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return AuthResponseSchema(
        user_id=result.user_id,
        email=result.email,
        full_name=result.full_name,
        access_token=result.access_token,
        refresh_token=result.refresh_token,
    )


@router.post("/refresh", response_model=RefreshResponseSchema)
async def refresh(
    request: RefreshRequestSchema,
    use_case: RefreshTokenUseCase = Depends(get_refresh_token_use_case),
) -> RefreshResponseSchema:
    """Menerbitkan access token baru menggunakan refresh token."""
    try:
        result = await use_case.execute(RefreshTokenInput(refresh_token=request.refresh_token))
    except InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    return RefreshResponseSchema(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
    )


@router.post("/logout", response_model=MessageResponseSchema)
async def logout(
    request: RefreshRequestSchema,
    use_case: LogoutUseCase = Depends(get_logout_use_case),
) -> MessageResponseSchema:
    """Logout dengan mencabut refresh token."""
    try:
        await use_case.execute(RefreshTokenInput(refresh_token=request.refresh_token))
    except InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    return MessageResponseSchema(message="Logout berhasil")


@router.post("/change-password", response_model=MessageResponseSchema)
async def change_password(
    request: ChangePasswordRequestSchema,
    user_id: uuid.UUID = Depends(rate_limit_change_password),
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponseSchema:
    """Mengganti password user yang sedang login."""
    use_case = ChangePasswordUseCase(
        user_repository=PostgreSQLUserRepository(session),
        password_hasher=PasswordHasher(),
    )
    try:
        await use_case.execute(ChangePasswordInput(
            user_id=user_id,
            current_password=request.current_password,
            new_password=request.new_password,
        ))
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return MessageResponseSchema(message="Password berhasil diubah")


@router.post("/forgot-password", response_model=MessageResponseSchema)
async def forgot_password(
    http_request: Request,
    request: RequestPasswordResetRequestSchema,
    use_case: RequestPasswordResetUseCase = Depends(get_request_password_reset_use_case),
    redis_client=Depends(get_redis_client),
) -> MessageResponseSchema:
    """
    Memulai alur reset password.

    Response SELALU generik, identik baik email terdaftar maupun tidak --
    mencegah user enumeration attack. Token reset TIDAK PERNAH dikembalikan
    lewat API; dikirim ke email user lewat EmailRepository (lihat
    get_email_repository di auth_dependencies.py -- ConsoleEmailRepository
    saat development, SMTPEmailRepository sungguhan di environment lain).

    Rate limit (P1-3) diberlakukan SEBELUM use case dipanggil, dengan key
    yang sama untuk email terdaftar/tidak -- tidak membuka celah
    enumeration baru (lihat enforce_forgot_password_rate_limit).
    """
    await enforce_forgot_password_rate_limit(http_request, request.email, redis_client)
    await use_case.execute(RequestPasswordResetInput(email=request.email))

    return MessageResponseSchema(
        message="Jika email terdaftar, instruksi reset password telah dikirim ke email tersebut."
    )


@router.post("/reset-password", response_model=MessageResponseSchema)
async def reset_password(
    request: ResetPasswordRequestSchema,
    use_case: ResetPasswordUseCase = Depends(get_reset_password_use_case),
    _rate_limit: None = Depends(rate_limit_reset_password),
) -> MessageResponseSchema:
    """Menyelesaikan alur reset password menggunakan token yang diterima."""
    try:
        await use_case.execute(
            reset_token=request.reset_token,
            new_password=request.new_password,
        )
    except InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return MessageResponseSchema(message="Password berhasil direset. Silakan login dengan password baru.")

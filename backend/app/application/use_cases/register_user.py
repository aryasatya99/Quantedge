"""
Use Case: RegisterUserUseCase

Mengorkestrasi alur pendaftaran user baru:
1. Validasi email belum terdaftar
2. Hash password dengan Argon2
3. Buat domain entity User baru
4. Simpan ke database (via UserRepository)
5. Generate access token + refresh token
6. Simpan refresh token ke Redis (via RefreshTokenRepository)

Use case ini bergantung pada ABSTRAKSI (UserRepository, RefreshTokenRepository
sebagai interface), bukan implementasi konkret -- ini yang memungkinkan
use case ini dites tanpa perlu PostgreSQL atau Redis sungguhan (pakai
fake/mock repository saat unit testing nanti).
"""

from app.application.dto.auth_dto import AuthTokenOutput, RegisterUserInput
from app.domain.entities.user import User
from app.domain.exceptions.domain_exceptions import UserAlreadyExistsError
from app.domain.repositories.refresh_token_repository import RefreshTokenRepository
from app.domain.repositories.user_repository import UserRepository
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher


class RegisterUserUseCase:
    """Use case untuk mendaftarkan user baru ke sistem QuantEdge."""

    def __init__(
        self,
        user_repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
        password_hasher: PasswordHasher,
        jwt_handler: JWTHandler,
        refresh_token_ttl_seconds: int,
    ) -> None:
        self._user_repository = user_repository
        self._refresh_token_repository = refresh_token_repository
        self._password_hasher = password_hasher
        self._jwt_handler = jwt_handler
        self._refresh_token_ttl_seconds = refresh_token_ttl_seconds

    async def execute(self, input_data: RegisterUserInput) -> AuthTokenOutput:
        """Menjalankan alur registrasi user baru, mengembalikan token pair."""
        email = Email(input_data.email)

        if await self._user_repository.exists_by_email(email):
            raise UserAlreadyExistsError(f"Email sudah terdaftar: {email}")

        hashed_password = self._password_hasher.hash(input_data.password)

        user = User.create_new(
            email=email,
            hashed_password=hashed_password,
            full_name=input_data.full_name,
        )
        saved_user = await self._user_repository.save(user)

        access_token = self._jwt_handler.create_access_token(saved_user.id)
        refresh_token, jti, _ = self._jwt_handler.create_refresh_token(saved_user.id)

        await self._refresh_token_repository.store(
            jti=jti,
            user_id=saved_user.id,
            ttl_seconds=self._refresh_token_ttl_seconds,
        )

        return AuthTokenOutput(
            user_id=saved_user.id,
            email=str(saved_user.email),
            full_name=saved_user.full_name,
            access_token=access_token,
            refresh_token=refresh_token,
        )

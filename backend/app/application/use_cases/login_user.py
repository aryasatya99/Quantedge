"""
Use Case: LoginUseCase

Mengorkestrasi alur login:
1. Cari user berdasarkan email
2. Verifikasi password cocok dengan hash tersimpan
3. Cek user masih aktif (is_active)
4. Generate access token + refresh token baru
5. Simpan refresh token ke Redis

Penting: pesan error untuk "email tidak ditemukan" dan "password salah"
SENGAJA disamakan (InvalidCredentialsError generik), bukan dibedakan.
Ini praktik keamanan standar untuk mencegah "user enumeration attack" --
penyerang tidak bisa menebak-nebak email mana yang terdaftar hanya
dengan melihat pesan error yang berbeda.
"""

from app.application.dto.auth_dto import AuthTokenOutput, LoginInput
from app.domain.exceptions.domain_exceptions import InvalidCredentialsError
from app.domain.repositories.refresh_token_repository import RefreshTokenRepository
from app.domain.repositories.user_repository import UserRepository
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher


class LoginUseCase:
    """Use case untuk autentikasi user yang sudah terdaftar."""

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

    async def execute(self, input_data: LoginInput) -> AuthTokenOutput:
        """Menjalankan alur login, mengembalikan token pair jika berhasil."""
        email = Email(input_data.email)
        user = await self._user_repository.find_by_email(email)

        if user is None:
            raise InvalidCredentialsError("Email atau password salah")

        if not self._password_hasher.verify(input_data.password, user.hashed_password):
            raise InvalidCredentialsError("Email atau password salah")

        if not user.is_active:
            raise InvalidCredentialsError("Akun tidak aktif")

        access_token = self._jwt_handler.create_access_token(user.id)
        refresh_token, jti, _ = self._jwt_handler.create_refresh_token(user.id)

        await self._refresh_token_repository.store(
            jti=jti,
            user_id=user.id,
            ttl_seconds=self._refresh_token_ttl_seconds,
        )

        return AuthTokenOutput(
            user_id=user.id,
            email=str(user.email),
            full_name=user.full_name,
            access_token=access_token,
            refresh_token=refresh_token,
        )

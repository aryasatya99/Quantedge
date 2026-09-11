"""
Use Case: LogoutUseCase

Mengorkestrasi alur logout: mencabut (revoke) refresh token dari Redis,
sehingga tidak bisa dipakai lagi untuk mendapatkan access token baru.

Catatan penting: access token yang SUDAH diterbitkan sebelumnya TETAP
valid sampai masa berlakunya habis (karena JWT bersifat stateless dan
tidak dicek ke database/Redis setiap request demi performa). Ini adalah
trade-off standar sistem berbasis JWT -- itulah kenapa access token
sengaja dibuat berumur PENDEK (30 menit di konfigurasi kita).
"""

from app.application.dto.auth_dto import RefreshTokenInput
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.domain.repositories.refresh_token_repository import RefreshTokenRepository
from app.infrastructure.security.jwt_handler import JWTHandler


class LogoutUseCase:
    """Use case untuk logout, mencabut refresh token milik user."""

    def __init__(
        self,
        refresh_token_repository: RefreshTokenRepository,
        jwt_handler: JWTHandler,
    ) -> None:
        self._refresh_token_repository = refresh_token_repository
        self._jwt_handler = jwt_handler

    async def execute(self, input_data: RefreshTokenInput) -> None:
        """Mencabut refresh token yang diberikan."""
        payload = self._jwt_handler.decode_token(input_data.refresh_token, expected_type="refresh")
        jti = payload["jti"]
        await self._refresh_token_repository.revoke(jti)

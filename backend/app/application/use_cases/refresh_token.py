"""
Use Case: RefreshTokenUseCase

Mengorkestrasi alur penerbitan access token baru menggunakan refresh token.

Menerapkan "refresh token rotation": setiap kali refresh dilakukan,
refresh token LAMA di-revoke dan diganti dengan yang BARU. Ini best
practice keamanan -- jika refresh token lama dicuri, ia hanya bisa
dipakai satu kali sebelum kadaluarsa/revoked, mengurangi window
serangan dibanding refresh token yang tetap sama selama masa berlakunya.
"""

import uuid

from app.application.dto.auth_dto import RefreshTokenInput, RefreshTokenOutput
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.domain.repositories.refresh_token_repository import RefreshTokenRepository
from app.domain.repositories.user_repository import UserRepository
from app.infrastructure.security.jwt_handler import JWTHandler


class RefreshTokenUseCase:
    """Use case untuk menerbitkan access token baru dari refresh token."""

    def __init__(
        self,
        user_repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
        jwt_handler: JWTHandler,
        refresh_token_ttl_seconds: int,
    ) -> None:
        self._user_repository = user_repository
        self._refresh_token_repository = refresh_token_repository
        self._jwt_handler = jwt_handler
        self._refresh_token_ttl_seconds = refresh_token_ttl_seconds

    async def execute(self, input_data: RefreshTokenInput) -> RefreshTokenOutput:
        """Memvalidasi refresh token dan menerbitkan token pair baru."""
        payload = self._jwt_handler.decode_token(input_data.refresh_token, expected_type="refresh")
        user_id = uuid.UUID(payload["sub"])
        jti = payload["jti"]

        if not await self._refresh_token_repository.is_valid(jti, user_id):
            raise InvalidTokenError("Refresh token tidak valid atau sudah di-revoke")

        user = await self._user_repository.find_by_id(user_id)
        if user is None or not user.is_active:
            raise InvalidTokenError("User tidak ditemukan atau tidak aktif")

        await self._refresh_token_repository.revoke(jti)

        new_access_token = self._jwt_handler.create_access_token(user.id)
        new_refresh_token, new_jti, _ = self._jwt_handler.create_refresh_token(user.id)

        await self._refresh_token_repository.store(
            jti=new_jti,
            user_id=user.id,
            ttl_seconds=self._refresh_token_ttl_seconds,
        )

        return RefreshTokenOutput(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
        )

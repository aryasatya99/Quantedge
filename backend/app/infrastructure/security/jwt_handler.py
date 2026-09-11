"""
JWT Handler Service

Bertanggung jawab membuat (encode) dan membaca (decode) JSON Web Token
untuk access token dan refresh token. Menggunakan PyJWT, algoritma HS256
(symmetric key - cukup untuk kebutuhan kita karena backend adalah satu
service yang men-generate dan memverifikasi token yang sama, berbeda
dengan RS256 yang dibutuhkan jika verifikasi dilakukan oleh service lain).
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt

from app.core.config import get_settings
from app.domain.exceptions.domain_exceptions import InvalidTokenError

settings = get_settings()

TokenType = Literal["access", "refresh"]


class JWTHandler:
    """Membuat dan memvalidasi JWT access & refresh token."""

    def __init__(self) -> None:
        self._secret_key = settings.JWT_SECRET_KEY
        self._algorithm = settings.JWT_ALGORITHM
        self._access_expire_minutes = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        self._refresh_expire_days = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS

    def create_access_token(self, user_id: uuid.UUID) -> str:
        """Membuat access token berumur pendek untuk otorisasi API calls."""
        expire = datetime.now(timezone.utc) + timedelta(minutes=self._access_expire_minutes)
        payload = {
            "sub": str(user_id),
            "type": "access",
            "exp": expire,
            "iat": datetime.now(timezone.utc),
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def create_refresh_token(self, user_id: uuid.UUID) -> tuple[str, str, datetime]:
        """
        Membuat refresh token berumur panjang.

        Mengembalikan tuple (token, jti, expire_at) karena jti dan
        expire_at dibutuhkan oleh use case untuk menyimpan refresh token
        ini ke Redis dengan TTL yang sesuai.
        """
        jti = str(uuid.uuid4())
        expire = datetime.now(timezone.utc) + timedelta(days=self._refresh_expire_days)
        payload = {
            "sub": str(user_id),
            "type": "refresh",
            "jti": jti,
            "exp": expire,
            "iat": datetime.now(timezone.utc),
        }
        token = jwt.encode(payload, self._secret_key, algorithm=self._algorithm)
        return token, jti, expire

    def decode_token(self, token: str, expected_type: TokenType) -> dict:
        """
        Mendekode dan memvalidasi JWT token.

        Melempar InvalidTokenError (domain exception, bukan exception
        milik PyJWT) jika token expired, signature tidak valid, atau
        tipe token tidak sesuai yang diharapkan (misalnya access token
        dipakai di endpoint yang butuh refresh token).
        """
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[self._algorithm])
        except jwt.ExpiredSignatureError:
            raise InvalidTokenError("Token sudah kedaluwarsa")
        except jwt.InvalidTokenError:
            raise InvalidTokenError("Token tidak valid")

        if payload.get("type") != expected_type:
            raise InvalidTokenError(f"Tipe token tidak sesuai, diharapkan '{expected_type}'")

        return payload

"""
Dependency Injection: Current User

Menyediakan dependency untuk mengekstrak dan memvalidasi access token
dari header Authorization, lalu mengembalikan user_id yang sedang login.

Ini adalah dependency yang akan dipakai oleh SEMUA endpoint yang butuh
mengetahui identitas user (Portfolio, dan fitur-fitur berikutnya yang
butuh autentikasi).
"""

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.infrastructure.security.jwt_handler import JWTHandler

_security = HTTPBearer()


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(_security),
) -> uuid.UUID:
    """
    Mengekstrak dan memvalidasi access token dari header Authorization,
    mengembalikan user_id yang sedang login.

    Melempar HTTP 401 jika token tidak ada, tidak valid, atau expired.
    """
    jwt_handler = JWTHandler()
    try:
        payload = jwt_handler.decode_token(credentials.credentials, expected_type="access")
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return uuid.UUID(payload["sub"])

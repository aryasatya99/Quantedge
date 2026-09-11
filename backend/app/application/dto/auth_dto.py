"""
Application DTOs untuk Auth Use Cases

DTO (Data Transfer Object) adalah struktur data sederhana untuk membawa
data masuk/keluar dari use case, TERPISAH dari domain entity dan dari
Pydantic schema milik presentation layer.

Kenapa tidak langsung pakai domain entity User sebagai return value?
Karena use case seperti LoginUseCase perlu mengembalikan User BESERTA
access_token dan refresh_token -- ini bukan tanggung jawab User entity
untuk membawa data token. DTO membungkus kombinasi data ini dengan rapi.
"""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class RegisterUserInput:
    """Input untuk RegisterUserUseCase."""

    email: str
    password: str
    full_name: str


@dataclass(frozen=True)
class LoginInput:
    """Input untuk LoginUseCase."""

    email: str
    password: str


@dataclass(frozen=True)
class AuthTokenOutput:
    """
    Output berisi sepasang token setelah register/login berhasil.

    Dikembalikan oleh RegisterUserUseCase dan LoginUseCase.
    """

    user_id: uuid.UUID
    email: str
    full_name: str
    access_token: str
    refresh_token: str


@dataclass(frozen=True)
class RefreshTokenInput:
    """Input untuk RefreshTokenUseCase."""

    refresh_token: str


@dataclass(frozen=True)
class RefreshTokenOutput:
    """Output berisi access_token baru setelah refresh berhasil."""

    access_token: str
    refresh_token: str

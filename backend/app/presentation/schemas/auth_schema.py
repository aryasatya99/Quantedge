"""
Presentation Schemas: Auth Request & Response

Pydantic schema adalah lapisan validasi & serialisasi untuk HTTP layer.
Schema ini TERPISAH dari DTO application layer (auth_dto.py) -- meskipun
strukturnya mirip, keduanya punya tanggung jawab berbeda:
- DTO (application): kontrak data antar use case, tidak tahu HTTP
- Schema (presentation): kontrak data JSON request/response, validasi otomatis oleh Pydantic
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequestSchema(BaseModel):
    """Request body untuk POST /auth/register."""

    email: EmailStr = Field(..., description="Alamat email untuk registrasi")
    password: str = Field(..., min_length=8, description="Password minimal 8 karakter")
    full_name: str = Field(..., min_length=1, max_length=255, description="Nama lengkap")


class LoginRequestSchema(BaseModel):
    """Request body untuk POST /auth/login."""

    email: EmailStr = Field(..., description="Alamat email terdaftar")
    password: str = Field(..., description="Password akun")


class RefreshRequestSchema(BaseModel):
    """Request body untuk POST /auth/refresh dan /auth/logout."""

    refresh_token: str = Field(..., description="Refresh token yang diterima saat login/register")


class AuthResponseSchema(BaseModel):
    """Response setelah register/login berhasil, berisi token pair."""

    user_id: uuid.UUID
    email: str
    full_name: str
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshResponseSchema(BaseModel):
    """Response setelah refresh token berhasil."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MessageResponseSchema(BaseModel):
    """Response sederhana berisi pesan (dipakai untuk logout)."""

    message: str


class ChangePasswordRequestSchema(BaseModel):
    """Request body untuk POST /auth/change-password."""

    current_password: str = Field(..., description="Password saat ini")
    new_password: str = Field(..., min_length=8, description="Password baru, minimal 8 karakter")


class RequestPasswordResetRequestSchema(BaseModel):
    """Request body untuk POST /auth/forgot-password."""

    email: EmailStr = Field(..., description="Email akun yang ingin di-reset passwordnya")


class ResetPasswordRequestSchema(BaseModel):
    """Request body untuk POST /auth/reset-password."""

    reset_token: str = Field(..., description="Token reset yang diterima")
    new_password: str = Field(..., min_length=8, description="Password baru, minimal 8 karakter")

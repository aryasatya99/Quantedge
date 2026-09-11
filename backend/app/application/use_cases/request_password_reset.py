"""
Use Case: RequestPasswordResetUseCase

Mengorkestrasi alur permintaan reset password: generate token acak,
simpan di Redis dengan TTL, lalu kirim token tersebut ke email user lewat
EmailRepository -- token TIDAK PERNAH dikembalikan lewat response API.

Untuk mencegah user enumeration attack, use case ini tidak melempar
exception maupun mengembalikan nilai yang berbeda antara email terdaftar
dan tidak terdaftar -- caller (router) SELALU mengembalikan pesan generik
yang sama, sama seperti prinsip LoginUseCase.
"""

import uuid

from app.application.dto.password_reset_dto import RequestPasswordResetInput
from app.domain.repositories.email_repository import EmailRepository
from app.domain.repositories.user_repository import UserRepository
from app.domain.value_objects.email import Email

_RESET_TOKEN_TTL_MINUTES = 15
_RESET_TOKEN_KEY_PREFIX = "password_reset_token:"


class RequestPasswordResetUseCase:
    """Use case untuk memulai alur reset password."""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_client,
        email_repository: EmailRepository,
    ) -> None:
        self._user_repository = user_repository
        self._redis = redis_client
        self._email_repository = email_repository

    async def execute(self, input_data: RequestPasswordResetInput) -> None:
        """
        Menjalankan alur permintaan reset password.

        Tidak mengembalikan apa pun ke caller -- baik token maupun indikasi
        user ditemukan atau tidak. Response HTTP untuk kasus ini SENGAJA
        generik di semua kondisi, dikonstruksi oleh router, bukan di sini.
        """
        email = Email(input_data.email)
        user = await self._user_repository.find_by_email(email)

        if user is None:
            return

        reset_token = str(uuid.uuid4())
        key = f"{_RESET_TOKEN_KEY_PREFIX}{reset_token}"
        await self._redis.set(key, str(user.id), ex=_RESET_TOKEN_TTL_MINUTES * 60)

        await self._email_repository.send_password_reset_email(
            to_email=str(user.email),
            reset_token=reset_token,
            expires_in_minutes=_RESET_TOKEN_TTL_MINUTES,
        )

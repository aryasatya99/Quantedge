"""
Infrastructure Implementation: ConsoleEmailRepository

Implementasi EmailRepository KHUSUS untuk development/testing. Alih-alih
mengirim email sungguhan, token reset password ditulis ke log level DEBUG
lokal server -- TIDAK PERNAH ke response HTTP. Ini menggantikan perilaku
lama yang mengembalikan reset_token langsung di response API: developer
tetap bisa menguji alur reset password end-to-end lewat terminal server,
tanpa membocorkan token ke caller (lihat get_email_repository di
auth_dependencies.py -- kelas ini hanya dipilih saat APP_ENV=development,
tidak pernah di production).
"""

import logging

from app.domain.repositories.email_repository import EmailRepository

logger = logging.getLogger(__name__)


class ConsoleEmailRepository(EmailRepository):
    """Menulis 'email' reset password ke log lokal, untuk development/testing."""

    async def send_password_reset_email(
        self, to_email: str, reset_token: str, expires_in_minutes: int
    ) -> None:
        logger.debug(
            "[DEV EMAIL] Password reset untuk %s -- token=%s (berlaku %d menit)",
            to_email,
            reset_token,
            expires_in_minutes,
        )

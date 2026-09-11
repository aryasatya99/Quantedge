"""
Repository Interface: EmailRepository

Abstraksi untuk mengirim email transaksional ke user, mengikuti pola yang
sama dengan repository lain di project ini (mis. MarketDataRepository --
juga bukan persistence sungguhan, tapi kontrak abstrak untuk dependency
eksternal). Use case bergantung pada abstraksi ini, bukan pada
implementasi konkret (SMTP, console log, dst).
"""

from abc import ABC, abstractmethod


class EmailRepository(ABC):
    """Kontrak abstrak untuk mengirim email transaksional ke user."""

    @abstractmethod
    async def send_password_reset_email(
        self, to_email: str, reset_token: str, expires_in_minutes: int
    ) -> None:
        """Mengirim email berisi instruksi & token reset password ke user."""
        raise NotImplementedError

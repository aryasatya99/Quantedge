"""
Fake Repository: FakeEmailRepository

Implementasi in-memory dari EmailRepository untuk testing -- menangkap
"email" yang dikirim ke memori alih-alih benar-benar mengirim SMTP,
sehingga test bisa memverifikasi email password reset terkirim dan
mengambil token yang dikirim untuk dipakai lebih lanjut di alur
reset-password (mensimulasikan user yang membuka emailnya).
"""

from dataclasses import dataclass

from app.domain.repositories.email_repository import EmailRepository


@dataclass(frozen=True)
class SentEmail:
    to_email: str
    reset_token: str
    expires_in_minutes: int


class FakeEmailRepository(EmailRepository):
    """Menangkap email yang 'dikirim' ke memori, khusus untuk testing."""

    def __init__(self) -> None:
        self.sent_emails: list[SentEmail] = []

    async def send_password_reset_email(
        self, to_email: str, reset_token: str, expires_in_minutes: int
    ) -> None:
        self.sent_emails.append(SentEmail(to_email, reset_token, expires_in_minutes))

    def last_token_for(self, to_email: str) -> str | None:
        """Mengambil reset token terakhir yang 'dikirim' ke email tertentu."""
        for sent in reversed(self.sent_emails):
            if sent.to_email == to_email:
                return sent.reset_token
        return None

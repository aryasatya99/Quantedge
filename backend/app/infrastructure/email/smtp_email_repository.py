"""
Infrastructure Implementation: SMTPEmailRepository

Implementasi EmailRepository untuk production: mengirim email sungguhan
lewat SMTP (kompatibel dengan SendGrid, Amazon SES, Mailgun, Gmail SMTP
relay, dst -- apa pun yang bicara protokol SMTP standar). Seluruh
kredensial (host, username, password) diambil dari environment variable
lewat Settings, TIDAK PERNAH di-hardcode di sini (lihat .env.example
untuk daftar variabel yang dibutuhkan).
"""

import asyncio
import smtplib
from email.mime.text import MIMEText

from app.domain.repositories.email_repository import EmailRepository


class SMTPEmailRepository(EmailRepository):
    """Mengirim email reset password sungguhan lewat SMTP."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
        use_tls: bool,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_email = from_email
        self._use_tls = use_tls

    async def send_password_reset_email(
        self, to_email: str, reset_token: str, expires_in_minutes: int
    ) -> None:
        """
        Mengirim email lewat smtplib di thread terpisah -- smtplib bersifat
        blocking (bukan native async), jadi dijalankan lewat asyncio.to_thread
        supaya tidak memblokir event loop FastAPI.
        """
        await asyncio.to_thread(self._send_sync, to_email, reset_token, expires_in_minutes)

    def _send_sync(self, to_email: str, reset_token: str, expires_in_minutes: int) -> None:
        message = MIMEText(
            f"Gunakan kode berikut untuk reset password akun QuantEdge Anda:\n\n"
            f"{reset_token}\n\n"
            f"Kode ini berlaku selama {expires_in_minutes} menit. Abaikan email ini "
            f"jika Anda tidak meminta reset password."
        )
        message["Subject"] = "Reset Password QuantEdge"
        message["From"] = self._from_email
        message["To"] = to_email

        with smtplib.SMTP(self._host, self._port) as server:
            if self._use_tls:
                server.starttls()
            if self._username and self._password:
                server.login(self._username, self._password)
            server.send_message(message)

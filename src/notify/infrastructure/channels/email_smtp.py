"""Adaptador de entrega por e-mail via SMTP."""

import asyncio
import smtplib
from email.message import EmailMessage

from notify.domain.exceptions import PermanentError, TransientError
from notify.infrastructure.channels.base import BaseChannel


# Padrão Adapter / Strategy: adapta a biblioteca smtplib para a porta NotificationChannel.
class EmailSmtpChannel(BaseChannel):
    """Canal de entrega de notificações via protocolo SMTP."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 1025,
        sender: str = "no-reply@notify.local",
        timeout_s: float = 5.0,
    ) -> None:
        super().__init__(name="email")
        self.host = host
        self.port = port
        self.sender = sender
        self.timeout_s = timeout_s

    def _validate(self, recipient: str, body: str) -> None:
        super()._validate(recipient, body)
        if "@" not in recipient:
            raise PermanentError(f"Invalid email recipient: '{recipient}'")

    def _send_sync(self, recipient: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self.sender
        msg["To"] = recipient
        msg["Subject"] = subject or "Notificação"
        msg.set_content(body)

        try:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout_s) as smtp:
                smtp.send_message(msg)
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as exc:
            raise PermanentError(f"SMTP rejected message: {exc}") from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise TransientError(f"SMTP transient failure: {exc}") from exc

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        await asyncio.to_thread(self._send_sync, recipient, subject, body)

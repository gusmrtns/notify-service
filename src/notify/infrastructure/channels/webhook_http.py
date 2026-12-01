"""Adaptador de entrega por webhook HTTP."""

import httpx

from notify.domain.exceptions import PermanentError, TransientError
from notify.infrastructure.channels.base import BaseChannel


# Padrão Adapter / Strategy: adapta requisições HTTP POST para a porta NotificationChannel.
class WebhookHttpChannel(BaseChannel):
    """Canal de entrega de notificações via HTTP POST para URLs de webhook."""

    def __init__(
        self,
        timeout_s: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(name="webhook")
        self.timeout_s = timeout_s
        self._transport = transport

    def _validate(self, recipient: str, body: str) -> None:
        super()._validate(recipient, body)
        if not (recipient.startswith("http://") or recipient.startswith("https://")):
            raise PermanentError(f"Invalid webhook URL: '{recipient}'")

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        payload = {"recipient": recipient, "subject": subject, "body": body}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_s,
                transport=self._transport,
            ) as client:
                response = await client.post(recipient, json=payload)
        except httpx.RequestError as exc:
            raise TransientError(f"Webhook connection error: {exc}") from exc

        if response.status_code == 429 or response.status_code >= 500:
            raise TransientError(f"Webhook returned HTTP {response.status_code}")
        if response.status_code >= 400:
            raise PermanentError(f"Webhook rejected payload with HTTP {response.status_code}")

"""Provedor simulado de SMS com taxa de falha configurável para demonstração de resiliência."""

import random

from notify.domain.exceptions import TransientError
from notify.infrastructure.channels.base import BaseChannel


class FakeSmsChannel(BaseChannel):
    """Canal simulado de SMS com taxa de falha ajustável em tempo de execução."""

    def __init__(self, failure_rate: float = 0.0) -> None:
        super().__init__(name="sms")
        self.failure_rate = failure_rate
        self.sent_messages: list[dict[str, str]] = []

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        if self.failure_rate > 0.0 and random.random() < self.failure_rate:
            raise TransientError("Fake SMS provider simulated outage")

        self.sent_messages.append(
            {"recipient": recipient, "subject": subject, "body": body}
        )

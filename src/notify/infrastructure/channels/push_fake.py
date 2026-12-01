"""Provedor simulado de Push Notification com taxa de falha configurável."""

import random

from notify.domain.exceptions import TransientError
from notify.infrastructure.channels.base import BaseChannel


class FakePushChannel(BaseChannel):
    """Canal simulado de Push Notification com taxa de falha ajustável."""

    def __init__(self, failure_rate: float = 0.0) -> None:
        super().__init__(name="push")
        self.failure_rate = failure_rate
        self.sent_messages: list[dict[str, str]] = []

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        if self.failure_rate > 0.0 and random.random() < self.failure_rate:
            raise TransientError("Fake Push provider simulated outage")

        self.sent_messages.append(
            {"recipient": recipient, "subject": subject, "body": body}
        )

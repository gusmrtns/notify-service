"""Teste que comprova o tutorial de extensão (docs/extending.md) com um novo canal."""

from notify.config import ChannelConfig
from notify.infrastructure.channels.base import BaseChannel
from notify.infrastructure.channels.registry import ChannelRegistry


class TelegramFakeChannel(BaseChannel):
    """Canal de exemplo criado seguindo docs/extending.md."""

    def __init__(self) -> None:
        super().__init__(name="telegram")
        self.sent_messages: list[dict[str, str]] = []

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        self.sent_messages.append(
            {"recipient": recipient, "subject": subject, "body": body}
        )


async def test_extending_registry_with_new_channel_and_resilience() -> None:
    """Valida que um canal novo herda Template Method + Retry + Circuit Breaker."""
    registry = ChannelRegistry()
    registry.register_factory("telegram", lambda _cfg: TelegramFakeChannel())
    registry.build_from_config(
        {"telegram": ChannelConfig(enabled=True)},
        with_resilience=True,
    )

    channel = registry.get("telegram")
    await channel.send("@maria", "Aviso", "Novo canal funcionando!")

    statuses = registry.get_channel_statuses()
    assert len(statuses) == 1
    assert statuses[0]["channel"] == "telegram"
    assert statuses[0]["circuit_breaker"]["state"] == "CLOSED"

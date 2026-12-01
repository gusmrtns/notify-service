"""Entidades puras do domínio (Notification, Template, Tenant, DeliveryAttempt)."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from notify.domain.enums import NotificationStatus


def _utc_now() -> datetime:
    """Retorna o instante atual em UTC."""
    return datetime.now(UTC)


@dataclass(slots=True)
class Tenant:
    """Sistema consumidor autenticado por API Key."""

    name: str
    api_key: str
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class Template:
    """Modelo reutilizável de mensagem com variáveis por tenant."""

    tenant_id: str
    name: str
    channel: str
    subject: str
    body: str
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class DeliveryAttempt:
    """Registro de uma tentativa individual de entrega em um canal."""

    channel: str
    success: bool
    attempt_number: int = 1
    error: str | None = None
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class Notification:
    """Entidade central que representa um pedido de notificação e seu histórico."""

    tenant_id: str
    channel: str
    recipient: str
    template_name: str
    variables: dict[str, Any] = field(default_factory=dict)
    fallback_channels: list[str] = field(default_factory=list)
    rendered_subject: str = ""
    rendered_body: str = ""
    idempotency_key: str | None = None
    status: NotificationStatus = NotificationStatus.PENDING
    attempts: list[DeliveryAttempt] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def record_attempt(
        self,
        channel: str,
        success: bool,
        attempt_number: int = 1,
        error: str | None = None,
    ) -> None:
        """Adiciona uma tentativa de entrega ao histórico da notificação."""
        self.attempts.append(
            DeliveryAttempt(
                channel=channel,
                success=success,
                attempt_number=attempt_number,
                error=error,
            )
        )
        self.updated_at = _utc_now()

    def mark_sent(self) -> None:
        """Marca a notificação como entregue pelo canal principal."""
        self.status = NotificationStatus.SENT
        self.updated_at = _utc_now()

    def mark_fallback_sent(self) -> None:
        """Marca a notificação como entregue por um canal de fallback."""
        self.status = NotificationStatus.FALLBACK_SENT
        self.updated_at = _utc_now()

    def mark_failed(self) -> None:
        """Marca a notificação como falha definitiva após esgotar canais."""
        self.status = NotificationStatus.FAILED
        self.updated_at = _utc_now()

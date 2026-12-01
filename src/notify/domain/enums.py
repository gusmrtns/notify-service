"""Enumerações do domínio (NotificationStatus, ChannelType, CircuitState)."""

from enum import StrEnum


class NotificationStatus(StrEnum):
    """Ciclo de vida de uma notificação."""

    PENDING = "PENDING"
    SENT = "SENT"
    FALLBACK_SENT = "FALLBACK_SENT"
    FAILED = "FAILED"


class ChannelType(StrEnum):
    """Canais de entrega suportados pelo serviço."""

    EMAIL = "email"
    WEBHOOK = "webhook"
    SMS = "sms"
    PUSH = "push"


class CircuitState(StrEnum):
    """Estados possíveis do Circuit Breaker."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

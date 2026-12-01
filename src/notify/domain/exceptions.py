"""Exceções de domínio para classificação de falhas e regras de negócio."""


class NotifyDomainError(Exception):
    """Exceção base do domínio do notify-service."""


class TransientError(NotifyDomainError):
    """Falha temporária (timeout, 503, indisponibilidade) elegível para Retry."""


class PermanentError(NotifyDomainError):
    """Falha definitiva (payload inválido, destinatário incorreto) sem Retry."""


class CircuitOpenError(NotifyDomainError):
    """Disparada quando o Circuit Breaker está aberto (fail-fast)."""

    def __init__(self, channel: str, message: str | None = None) -> None:
        self.channel = channel
        super().__init__(message or f"Circuit breaker is OPEN for channel '{channel}'")


class TemplateNotFoundError(NotifyDomainError):
    """Template não encontrado para o tenant informado."""


class ChannelNotFoundError(NotifyDomainError):
    """Canal solicitado não está registrado ou habilitado."""


class NotificationNotFoundError(NotifyDomainError):
    """Notificação não encontrada para o tenant informado."""


class UnauthorizedTenantError(NotifyDomainError):
    """API Key ausente ou inválida."""

"""Portas (interfaces) do domínio para canais, repositórios, renderização e relógio."""

from typing import Any, Protocol

from notify.domain.entities import Notification, Template, Tenant
from notify.domain.enums import NotificationStatus


# Padrão Ports & Adapters (Arquitetura Hexagonal):
# Estas interfaces definem contratos puros no domínio para que a infraestrutura
# seja intercambiável sem alterar regras de negócio.
class NotificationChannel(Protocol):
    """Porta de saída para entrega de notificações em um canal específico."""

    @property
    def name(self) -> str:
        """Identificador do canal."""
        ...

    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Envia a mensagem renderizada ao destinatário."""
        ...


class TemplateRenderer(Protocol):
    """Porta de saída para renderização de templates com variáveis."""

    def render(self, template_text: str, variables: dict[str, Any]) -> str:
        """Substitui placeholders no texto do template usando as variáveis fornecidas."""
        ...


class NotificationRepository(Protocol):
    """Porta de persistência (Padrão Repository) para notificações, templates e tenants."""

    def save_notification(self, notification: Notification) -> None:
        """Persiste ou atualiza uma notificação e suas tentativas."""
        ...

    def get_notification(self, tenant_id: str, notification_id: str) -> Notification | None:
        """Busca uma notificação pelo ID pertencente ao tenant."""
        ...

    def list_notifications(
        self,
        tenant_id: str,
        status: NotificationStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Notification]:
        """Lista notificações de um tenant com filtro opcional de status e paginação."""
        ...

    def get_by_idempotency_key(
        self, tenant_id: str, idempotency_key: str
    ) -> Notification | None:
        """Busca notificação existente para evitar duplicidade por idempotência."""
        ...

    def save_template(self, template: Template) -> None:
        """Persiste ou atualiza um template do tenant."""
        ...

    def get_template(self, tenant_id: str, name: str) -> Template | None:
        """Busca um template pelo nome dentro do escopo do tenant."""
        ...

    def list_templates(self, tenant_id: str) -> list[Template]:
        """Lista todos os templates cadastrados para o tenant."""
        ...

    def save_tenant(self, tenant: Tenant) -> None:
        """Persiste um novo tenant."""
        ...

    def get_tenant_by_api_key(self, api_key: str) -> Tenant | None:
        """Recupera o tenant associado à API Key informada."""
        ...


class ChannelProvider(Protocol):
    """Porta de saída para obtenção de canais registrados pelo nome."""

    def get(self, name: str) -> NotificationChannel:
        """Retorna o canal correspondente ao nome ou lança ChannelNotFoundError."""
        ...


class Clock(Protocol):
    """Porta de relógio monotônico para permitir testes determinísticos sem sleep real."""

    def now(self) -> float:
        """Retorna o tempo atual em segundos."""
        ...

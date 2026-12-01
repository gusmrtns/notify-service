"""Caso de uso para consulta e listagem de notificações."""

from notify.domain.entities import Notification
from notify.domain.enums import NotificationStatus
from notify.domain.exceptions import NotificationNotFoundError
from notify.domain.ports import NotificationRepository


class GetNotificationUseCase:
    """Orquestra consultas de status e histórico de notificações."""

    def __init__(self, repository: NotificationRepository) -> None:
        self._repository = repository

    def get_by_id(self, tenant_id: str, notification_id: str) -> Notification:
        """Busca uma notificação do tenant pelo ID ou lança NotificationNotFoundError."""
        notification = self._repository.get_notification(tenant_id, notification_id)
        if notification is None:
            raise NotificationNotFoundError(f"Notification '{notification_id}' not found")
        return notification

    def list_by_tenant(
        self,
        tenant_id: str,
        status: NotificationStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Notification]:
        """Lista notificações do tenant com filtro opcional de status e paginação."""
        return self._repository.list_notifications(
            tenant_id=tenant_id,
            status=status,
            limit=limit,
            offset=offset,
        )

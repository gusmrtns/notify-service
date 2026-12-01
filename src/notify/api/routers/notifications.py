"""Routers de notificações (/v1/notifications)."""

from fastapi import APIRouter, Depends, Query, status

from notify.api.dependencies import (
    get_current_tenant,
    get_notification_use_case,
    get_send_use_case,
)
from notify.api.middleware.idempotency import get_idempotency_key
from notify.api.schemas import (
    DeliveryAttemptResponse,
    NotificationCreatedResponse,
    NotificationDetailResponse,
    SendNotificationRequest,
)
from notify.application.get_notification import GetNotificationUseCase
from notify.application.send_notification import SendNotificationUseCase
from notify.domain.entities import Notification, Tenant
from notify.domain.enums import NotificationStatus

router = APIRouter(prefix="/v1/notifications", tags=["notifications"])


def _to_detail(n: Notification) -> NotificationDetailResponse:
    return NotificationDetailResponse(
        id=n.id,
        channel=n.channel,
        recipient=n.recipient,
        template_name=n.template_name,
        status=n.status,
        rendered_subject=n.rendered_subject,
        rendered_body=n.rendered_body,
        fallback_channels=n.fallback_channels,
        attempts=[
            DeliveryAttemptResponse(
                channel=a.channel,
                success=a.success,
                attempt_number=a.attempt_number,
                error=a.error,
                created_at=a.created_at,
            )
            for a in n.attempts
        ],
        created_at=n.created_at,
        updated_at=n.updated_at,
    )


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=NotificationCreatedResponse,
    summary="Solicita o envio assíncrono de uma notificação",
)
async def create_notification(
    payload: SendNotificationRequest,
    tenant: Tenant = Depends(get_current_tenant),
    idempotency_key: str | None = Depends(get_idempotency_key),
    send_uc: SendNotificationUseCase = Depends(get_send_use_case),
) -> NotificationCreatedResponse:
    """Enfileira uma notificação para entrega em segundo plano com suporte a idempotência."""
    notification = await send_uc.enqueue(
        tenant_id=tenant.id,
        channel=payload.channel.value,
        recipient=payload.recipient,
        template_name=payload.template,
        variables=payload.variables,
        fallback_channels=[ch.value for ch in payload.fallback_channels],
        idempotency_key=idempotency_key,
    )
    return NotificationCreatedResponse(
        id=notification.id,
        status=notification.status,
        channel=notification.channel,
        created_at=notification.created_at,
    )


@router.get(
    "/{notification_id}",
    response_model=NotificationDetailResponse,
    summary="Consulta o status e histórico de tentativas de uma notificação",
)
def get_notification(
    notification_id: str,
    tenant: Tenant = Depends(get_current_tenant),
    get_uc: GetNotificationUseCase = Depends(get_notification_use_case),
) -> NotificationDetailResponse:
    """Retorna os detalhes e tentativas de entrega de uma notificação do tenant."""
    notification = get_uc.get_by_id(tenant.id, notification_id)
    return _to_detail(notification)


@router.get(
    "",
    response_model=list[NotificationDetailResponse],
    summary="Lista notificações do tenant com filtro por status e paginação",
)
def list_notifications(
    status_filter: NotificationStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_current_tenant),
    get_uc: GetNotificationUseCase = Depends(get_notification_use_case),
) -> list[NotificationDetailResponse]:
    """Lista as notificações do tenant autenticado."""
    items = get_uc.list_by_tenant(
        tenant_id=tenant.id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [_to_detail(n) for n in items]

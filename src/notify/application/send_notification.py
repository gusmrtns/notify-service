"""Caso de uso principal de envio de notificação com fallback entre canais."""

import asyncio
from typing import Any

from notify.domain.entities import Notification
from notify.domain.exceptions import NotifyDomainError, TemplateNotFoundError
from notify.domain.ports import ChannelProvider, NotificationRepository, TemplateRenderer


class SendNotificationUseCase:
    """Orquestra enfileiramento, renderização, entrega e fallback entre canais."""

    def __init__(
        self,
        repository: NotificationRepository,
        renderer: TemplateRenderer,
        channels: ChannelProvider,
        queue: asyncio.Queue[tuple[str, str]],
    ) -> None:
        self._repository = repository
        self._renderer = renderer
        self._channels = channels
        self._queue = queue

    async def enqueue(
        self,
        tenant_id: str,
        channel: str,
        recipient: str,
        template_name: str,
        variables: dict[str, Any] | None = None,
        fallback_channels: list[str] | None = None,
        idempotency_key: str | None = None,
    ) -> Notification:
        """Valida, renderiza, persiste como PENDING e enfileira para entrega assíncrona."""
        if idempotency_key:
            existing = self._repository.get_by_idempotency_key(tenant_id, idempotency_key)
            if existing is not None:
                return existing

        # Valida que o canal principal existe antes de aceitar
        self._channels.get(channel)

        template = self._repository.get_template(tenant_id, template_name)
        if template is None:
            raise TemplateNotFoundError(f"Template '{template_name}' not found")

        vars_dict = variables or {}
        rendered_subject = self._renderer.render(template.subject, vars_dict)
        rendered_body = self._renderer.render(template.body, vars_dict)

        notification = Notification(
            tenant_id=tenant_id,
            channel=channel,
            recipient=recipient,
            template_name=template_name,
            variables=vars_dict,
            fallback_channels=fallback_channels or [],
            rendered_subject=rendered_subject,
            rendered_body=rendered_body,
            idempotency_key=idempotency_key,
        )
        self._repository.save_notification(notification)
        await self._queue.put((tenant_id, notification.id))
        return notification

    # Padrão de Resiliência: Fallback entre canais.
    # Se o canal principal falhar definitivamente, tenta os canais alternativos em ordem.
    async def deliver(self, tenant_id: str, notification_id: str) -> Notification | None:
        """Processa a entrega de uma notificação tentando canal principal e fallbacks."""
        notification = self._repository.get_notification(tenant_id, notification_id)
        if notification is None:
            return None

        candidate_channels = [notification.channel, *notification.fallback_channels]

        for idx, channel_name in enumerate(candidate_channels):
            is_fallback = idx > 0
            try:
                channel = self._channels.get(channel_name)
                await channel.send(
                    recipient=notification.recipient,
                    subject=notification.rendered_subject,
                    body=notification.rendered_body,
                )
                notification.record_attempt(
                    channel=channel_name,
                    success=True,
                    attempt_number=idx + 1,
                )
                if is_fallback:
                    notification.mark_fallback_sent()
                else:
                    notification.mark_sent()
                self._repository.save_notification(notification)
                return notification
            except NotifyDomainError as exc:
                notification.record_attempt(
                    channel=channel_name,
                    success=False,
                    attempt_number=idx + 1,
                    error=str(exc),
                )
            except Exception as exc:  # pragma: no cover - rede/erro inesperado
                notification.record_attempt(
                    channel=channel_name,
                    success=False,
                    attempt_number=idx + 1,
                    error=str(exc),
                )

        notification.mark_failed()
        self._repository.save_notification(notification)
        return notification

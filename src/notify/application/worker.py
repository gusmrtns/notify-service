"""Worker assíncrono que consome a fila interna de notificações pendentes."""

import asyncio
import contextlib
import logging

from notify.application.send_notification import SendNotificationUseCase

logger = logging.getLogger(__name__)


class NotificationWorker:
    """Consumidor em segundo plano para entrega assíncrona de notificações."""

    def __init__(
        self,
        queue: asyncio.Queue[tuple[str, str]],
        sender: SendNotificationUseCase,
    ) -> None:
        self._queue = queue
        self._sender = sender
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        """Inicia a tarefa em segundo plano se ainda não estiver rodando."""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="notification-worker")

    async def stop(self) -> None:
        """Encerra o worker graciosamente."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None

    async def drain(self) -> None:
        """Aguarda o processamento de todos os itens atualmente na fila."""
        await self._queue.join()

    async def _run(self) -> None:
        while True:
            tenant_id, notification_id = await self._queue.get()
            try:
                await self._sender.deliver(tenant_id, notification_id)
            except Exception:  # pragma: no cover
                logger.exception(
                    "Unexpected error delivering notification id=%s", notification_id
                )
            finally:
                self._queue.task_done()

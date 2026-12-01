"""Teste de integração da camada de aplicação sem HTTP (persistência + worker + resiliência)."""

import asyncio

from notify.application.get_notification import GetNotificationUseCase
from notify.application.manage_templates import ManageTemplatesUseCase
from notify.application.send_notification import SendNotificationUseCase
from notify.application.worker import NotificationWorker
from notify.config import ChannelConfig, FakeConfig, RetryConfig
from notify.domain.entities import Tenant
from notify.domain.enums import NotificationStatus
from notify.infrastructure.channels.registry import create_default_registry
from notify.infrastructure.persistence.database import create_engine_and_sessionmaker, init_db
from notify.infrastructure.persistence.sqlite_repository import SQLiteNotificationRepository
from notify.infrastructure.templating.jinja_renderer import JinjaTemplateRenderer


def _build_repo() -> SQLiteNotificationRepository:
    engine, session_factory = create_engine_and_sessionmaker("sqlite:///:memory:")
    init_db(engine)
    return SQLiteNotificationRepository(session_factory)


async def test_full_application_flow_sent_idempotency_and_fallback() -> None:
    """Valida envio assíncrono, idempotência, fallback e falha definitiva sem HTTP."""
    repo = _build_repo()
    tenant = Tenant(name="escola", api_key="key-escola")
    repo.save_tenant(tenant)

    templates_uc = ManageTemplatesUseCase(repo)
    templates_uc.create_template(
        tenant_id=tenant.id,
        name="nota-lancada",
        channel="sms",
        subject="Nota de {{ disciplina }}",
        body="Olá {{ nome }}, sua nota foi {{ nota }}.",
    )

    configs = {
        "sms": ChannelConfig(
            enabled=True,
            fake=FakeConfig(failure_rate=0.0),
            retry=RetryConfig(max_attempts=2, base_delay_ms=1, max_delay_ms=5, jitter=False),
        ),
        "push": ChannelConfig(
            enabled=True,
            fake=FakeConfig(failure_rate=0.0),
            retry=RetryConfig(max_attempts=2, base_delay_ms=1, max_delay_ms=5, jitter=False),
        ),
    }
    registry = create_default_registry(configs, with_resilience=True)
    renderer = JinjaTemplateRenderer()
    queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()

    send_uc = SendNotificationUseCase(
        repository=repo,
        renderer=renderer,
        channels=registry,
        queue=queue,
    )
    get_uc = GetNotificationUseCase(repo)
    worker = NotificationWorker(queue=queue, sender=send_uc)
    worker.start()

    try:
        # 1. Envio normal (SENT)
        notif = await send_uc.enqueue(
            tenant_id=tenant.id,
            channel="sms",
            recipient="+5588999991111",
            template_name="nota-lancada",
            variables={"disciplina": "Reuso", "nome": "Ana", "nota": 9.5},
            fallback_channels=["push"],
            idempotency_key="nota-ana-1",
        )
        assert notif.status == NotificationStatus.PENDING
        await worker.drain()

        stored = get_uc.get_by_id(tenant.id, notif.id)
        assert stored.status == NotificationStatus.SENT
        assert stored.rendered_body == "Olá Ana, sua nota foi 9.5."
        assert len(stored.attempts) == 1
        assert stored.attempts[0].success is True

        # 2. Idempotência: mesma chave retorna mesma notificação sem duplicar
        dup = await send_uc.enqueue(
            tenant_id=tenant.id,
            channel="sms",
            recipient="+5588999991111",
            template_name="nota-lancada",
            variables={"disciplina": "Reuso", "nome": "Ana", "nota": 9.5},
            idempotency_key="nota-ana-1",
        )
        assert dup.id == notif.id

        # 3. Fallback: SMS falha 100%, Push entrega -> FALLBACK_SENT
        sms_resilient = registry.get("sms")
        sms_resilient.inner.failure_rate = 1.0  # type: ignore[attr-defined]

        notif_fb = await send_uc.enqueue(
            tenant_id=tenant.id,
            channel="sms",
            recipient="device-ana",
            template_name="nota-lancada",
            variables={"disciplina": "Reuso", "nome": "Ana", "nota": 10},
            fallback_channels=["push"],
        )
        await worker.drain()

        stored_fb = get_uc.get_by_id(tenant.id, notif_fb.id)
        assert stored_fb.status == NotificationStatus.FALLBACK_SENT
        assert len(stored_fb.attempts) == 2
        assert stored_fb.attempts[0].channel == "sms"
        assert stored_fb.attempts[0].success is False
        assert stored_fb.attempts[1].channel == "push"
        assert stored_fb.attempts[1].success is True

        # 4. Todos os canais falham -> FAILED
        push_resilient = registry.get("push")
        push_resilient.inner.failure_rate = 1.0  # type: ignore[attr-defined]

        notif_fail = await send_uc.enqueue(
            tenant_id=tenant.id,
            channel="sms",
            recipient="device-ana",
            template_name="nota-lancada",
            variables={"disciplina": "Reuso", "nome": "Ana", "nota": 8},
            fallback_channels=["push"],
        )
        await worker.drain()

        stored_fail = get_uc.get_by_id(tenant.id, notif_fail.id)
        assert stored_fail.status == NotificationStatus.FAILED
        assert len(stored_fail.attempts) == 2
    finally:
        await worker.stop()

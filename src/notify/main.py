"""Ponto de entrada da aplicação FastAPI."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from notify.api.errors import register_exception_handlers
from notify.api.routers.channels import router as channels_router
from notify.api.routers.health import router as health_router
from notify.api.routers.notifications import router as notifications_router
from notify.api.routers.templates import router as templates_router
from notify.application.send_notification import SendNotificationUseCase
from notify.application.worker import NotificationWorker
from notify.config import Settings, load_channels_config
from notify.domain.entities import Tenant
from notify.infrastructure.channels.registry import create_default_registry
from notify.infrastructure.persistence.database import create_engine_and_sessionmaker, init_db
from notify.infrastructure.persistence.sqlite_repository import SQLiteNotificationRepository
from notify.infrastructure.templating.jinja_renderer import JinjaTemplateRenderer


def create_app(settings: Settings | None = None, seed_demo: bool = True) -> FastAPI:
    """Cria e configura a instância principal da aplicação FastAPI."""
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine, session_factory = create_engine_and_sessionmaker(cfg.database_url)
        init_db(engine)
        repository = SQLiteNotificationRepository(session_factory)

        if seed_demo and repository.get_tenant_by_api_key("demo-api-key") is None:
            repository.save_tenant(Tenant(name="demo", api_key="demo-api-key"))

        channel_configs = load_channels_config(cfg.config_path)
        registry = create_default_registry(channel_configs, with_resilience=True)
        renderer = JinjaTemplateRenderer()
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()
        send_use_case = SendNotificationUseCase(
            repository=repository,
            renderer=renderer,
            channels=registry,
            queue=queue,
        )
        worker = NotificationWorker(queue=queue, sender=send_use_case)

        application.state.session_factory = session_factory
        application.state.repository = repository
        application.state.registry = registry
        application.state.send_use_case = send_use_case
        application.state.worker = worker

        worker.start()
        try:
            yield
        finally:
            await worker.stop()
            engine.dispose()

    application = FastAPI(
        title="notify-service",
        description=(
            "Serviço reutilizável de envio de notificações multicanal com resiliência "
            "(Retry, Circuit Breaker e Fallback)."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(notifications_router)
    application.include_router(templates_router)
    application.include_router(channels_router)
    return application


app = create_app()

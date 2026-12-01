"""Injeção de dependências FastAPI (autenticação de tenant, repositórios, casos de uso)."""

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session, sessionmaker

from notify.application.get_notification import GetNotificationUseCase
from notify.application.manage_templates import ManageTemplatesUseCase
from notify.application.send_notification import SendNotificationUseCase
from notify.domain.entities import Tenant
from notify.domain.exceptions import UnauthorizedTenantError
from notify.infrastructure.channels.registry import ChannelRegistry
from notify.infrastructure.persistence.sqlite_repository import SQLiteNotificationRepository


# Padrão Dependency Injection: desacopla os routers da construção de repositórios e casos de uso.
def get_repository(request: Request) -> SQLiteNotificationRepository:
    """Retorna o repositório configurado no estado da aplicação."""
    return request.app.state.repository  # type: ignore[no-any-return]


def get_session_factory(request: Request) -> sessionmaker[Session]:
    """Retorna a fábrica de sessões SQLAlchemy."""
    return request.app.state.session_factory  # type: ignore[no-any-return]


def get_registry(request: Request) -> ChannelRegistry:
    """Retorna o registro de canais ativos."""
    return request.app.state.registry  # type: ignore[no-any-return]


def get_send_use_case(request: Request) -> SendNotificationUseCase:
    """Retorna o caso de uso de envio de notificações."""
    return request.app.state.send_use_case  # type: ignore[no-any-return]


def get_notification_use_case(
    repo: SQLiteNotificationRepository = Depends(get_repository),
) -> GetNotificationUseCase:
    """Instancia o caso de uso de consulta de notificações."""
    return GetNotificationUseCase(repo)


def get_templates_use_case(
    repo: SQLiteNotificationRepository = Depends(get_repository),
) -> ManageTemplatesUseCase:
    """Instancia o caso de uso de gerenciamento de templates."""
    return ManageTemplatesUseCase(repo)


def get_current_tenant(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    repo: SQLiteNotificationRepository = Depends(get_repository),
) -> Tenant:
    """Autentica o sistema consumidor (tenant) via header X-API-Key."""
    if not x_api_key:
        raise UnauthorizedTenantError("Missing X-API-Key header")
    tenant = repo.get_tenant_by_api_key(x_api_key)
    if tenant is None:
        raise UnauthorizedTenantError("Invalid X-API-Key")
    return tenant

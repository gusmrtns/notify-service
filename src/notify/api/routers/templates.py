"""Routers de templates (/v1/templates)."""

from fastapi import APIRouter, Depends, status

from notify.api.dependencies import get_current_tenant, get_templates_use_case
from notify.api.schemas import CreateTemplateRequest, TemplateResponse
from notify.application.manage_templates import ManageTemplatesUseCase
from notify.domain.entities import Template, Tenant

router = APIRouter(prefix="/v1/templates", tags=["templates"])


def _to_response(t: Template) -> TemplateResponse:
    return TemplateResponse(
        id=t.id,
        name=t.name,
        channel=t.channel,
        subject=t.subject,
        body=t.body,
        created_at=t.created_at,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=TemplateResponse,
    summary="Cria ou atualiza um template de notificação",
)
def create_template(
    payload: CreateTemplateRequest,
    tenant: Tenant = Depends(get_current_tenant),
    templates_uc: ManageTemplatesUseCase = Depends(get_templates_use_case),
) -> TemplateResponse:
    """Cadastra um template reutilizável com placeholders Jinja2 para o tenant."""
    template = templates_uc.create_template(
        tenant_id=tenant.id,
        name=payload.name,
        channel=payload.channel.value,
        subject=payload.subject,
        body=payload.body,
    )
    return _to_response(template)


@router.get(
    "",
    response_model=list[TemplateResponse],
    summary="Lista os templates cadastrados do tenant",
)
def list_templates(
    tenant: Tenant = Depends(get_current_tenant),
    templates_uc: ManageTemplatesUseCase = Depends(get_templates_use_case),
) -> list[TemplateResponse]:
    """Retorna todos os templates do tenant autenticado."""
    return [_to_response(t) for t in templates_uc.list_templates(tenant.id)]


@router.get(
    "/{name}",
    response_model=TemplateResponse,
    summary="Detalha um template específico pelo nome",
)
def get_template(
    name: str,
    tenant: Tenant = Depends(get_current_tenant),
    templates_uc: ManageTemplatesUseCase = Depends(get_templates_use_case),
) -> TemplateResponse:
    """Busca um template pelo nome dentro do escopo do tenant."""
    return _to_response(templates_uc.get_template(tenant.id, name))

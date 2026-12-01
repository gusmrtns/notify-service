"""Casos de uso para criação e consulta de templates de notificação."""

from notify.domain.entities import Template
from notify.domain.exceptions import TemplateNotFoundError
from notify.domain.ports import NotificationRepository


class ManageTemplatesUseCase:
    """Orquestra criação, busca e listagem de templates por tenant."""

    def __init__(self, repository: NotificationRepository) -> None:
        self._repository = repository

    def create_template(
        self,
        tenant_id: str,
        name: str,
        channel: str,
        subject: str,
        body: str,
    ) -> Template:
        """Cria ou atualiza um template associado ao tenant."""
        template = Template(
            tenant_id=tenant_id,
            name=name,
            channel=channel,
            subject=subject,
            body=body,
        )
        self._repository.save_template(template)
        return template

    def get_template(self, tenant_id: str, name: str) -> Template:
        """Obtém um template pelo nome ou lança TemplateNotFoundError."""
        template = self._repository.get_template(tenant_id, name)
        if template is None:
            raise TemplateNotFoundError(f"Template '{name}' not found")
        return template

    def list_templates(self, tenant_id: str) -> list[Template]:
        """Lista todos os templates do tenant."""
        return self._repository.list_templates(tenant_id)

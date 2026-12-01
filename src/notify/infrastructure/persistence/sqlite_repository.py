"""Implementação do repositório de notificações e templates em SQLite."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from notify.domain.entities import DeliveryAttempt, Notification, Template, Tenant
from notify.domain.enums import NotificationStatus
from notify.infrastructure.persistence.models import (
    DeliveryAttemptModel,
    NotificationModel,
    TemplateModel,
    TenantModel,
)


# Padrão Repository: isola a persistência SQLAlchemy atrás da porta NotificationRepository.
class SQLiteNotificationRepository:
    """Repositório concreto baseado em SQLAlchemy (SQLite ou qualquer banco relacional)."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save_notification(self, notification: Notification) -> None:
        """Persiste ou atualiza uma notificação e suas tentativas."""
        with self._session_factory() as session:
            existing = session.get(NotificationModel, notification.id)
            if existing is None:
                model = NotificationModel(
                    id=notification.id,
                    tenant_id=notification.tenant_id,
                    channel=notification.channel,
                    recipient=notification.recipient,
                    template_name=notification.template_name,
                    variables=notification.variables,
                    fallback_channels=notification.fallback_channels,
                    rendered_subject=notification.rendered_subject,
                    rendered_body=notification.rendered_body,
                    idempotency_key=notification.idempotency_key,
                    status=notification.status.value,
                    created_at=notification.created_at,
                    updated_at=notification.updated_at,
                )
                session.add(model)
            else:
                model = existing
                model.status = notification.status.value
                model.rendered_subject = notification.rendered_subject
                model.rendered_body = notification.rendered_body
                model.updated_at = notification.updated_at
                model.attempts.clear()

            for attempt in notification.attempts:
                model.attempts.append(
                    DeliveryAttemptModel(
                        channel=attempt.channel,
                        success=attempt.success,
                        attempt_number=attempt.attempt_number,
                        error=attempt.error,
                        created_at=attempt.created_at,
                    )
                )
            session.commit()

    def get_notification(self, tenant_id: str, notification_id: str) -> Notification | None:
        """Busca uma notificação pelo ID pertencente ao tenant."""
        with self._session_factory() as session:
            stmt = (
                select(NotificationModel)
                .options(selectinload(NotificationModel.attempts))
                .where(
                    NotificationModel.tenant_id == tenant_id,
                    NotificationModel.id == notification_id,
                )
            )
            model = session.scalar(stmt)
            return self._to_notification(model) if model else None

    def list_notifications(
        self,
        tenant_id: str,
        status: NotificationStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Notification]:
        """Lista notificações do tenant com filtro opcional de status e paginação."""
        with self._session_factory() as session:
            stmt = (
                select(NotificationModel)
                .options(selectinload(NotificationModel.attempts))
                .where(NotificationModel.tenant_id == tenant_id)
                .order_by(NotificationModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            if status is not None:
                stmt = stmt.where(NotificationModel.status == status.value)
            models = session.scalars(stmt).all()
            return [self._to_notification(m) for m in models]

    def get_by_idempotency_key(
        self, tenant_id: str, idempotency_key: str
    ) -> Notification | None:
        """Busca notificação existente para garantir idempotência."""
        with self._session_factory() as session:
            stmt = (
                select(NotificationModel)
                .options(selectinload(NotificationModel.attempts))
                .where(
                    NotificationModel.tenant_id == tenant_id,
                    NotificationModel.idempotency_key == idempotency_key,
                )
            )
            model = session.scalar(stmt)
            return self._to_notification(model) if model else None

    def save_template(self, template: Template) -> None:
        """Persiste ou atualiza um template do tenant."""
        with self._session_factory() as session:
            stmt = select(TemplateModel).where(
                TemplateModel.tenant_id == template.tenant_id,
                TemplateModel.name == template.name,
            )
            existing = session.scalar(stmt)
            if existing is None:
                session.add(
                    TemplateModel(
                        id=template.id,
                        tenant_id=template.tenant_id,
                        name=template.name,
                        channel=template.channel,
                        subject=template.subject,
                        body=template.body,
                        created_at=template.created_at,
                    )
                )
            else:
                existing.channel = template.channel
                existing.subject = template.subject
                existing.body = template.body
            session.commit()

    def get_template(self, tenant_id: str, name: str) -> Template | None:
        """Busca um template pelo nome dentro do escopo do tenant."""
        with self._session_factory() as session:
            stmt = select(TemplateModel).where(
                TemplateModel.tenant_id == tenant_id,
                TemplateModel.name == name,
            )
            model = session.scalar(stmt)
            return self._to_template(model) if model else None

    def list_templates(self, tenant_id: str) -> list[Template]:
        """Lista todos os templates cadastrados para o tenant."""
        with self._session_factory() as session:
            stmt = (
                select(TemplateModel)
                .where(TemplateModel.tenant_id == tenant_id)
                .order_by(TemplateModel.name)
            )
            models = session.scalars(stmt).all()
            return [self._to_template(m) for m in models]

    def save_tenant(self, tenant: Tenant) -> None:
        """Persiste um novo tenant."""
        with self._session_factory() as session:
            existing = session.scalar(
                select(TenantModel).where(TenantModel.api_key == tenant.api_key)
            )
            if existing is None:
                session.add(
                    TenantModel(
                        id=tenant.id,
                        name=tenant.name,
                        api_key=tenant.api_key,
                        created_at=tenant.created_at,
                    )
                )
                session.commit()

    def get_tenant_by_api_key(self, api_key: str) -> Tenant | None:
        """Recupera o tenant associado à API Key informada."""
        with self._session_factory() as session:
            model = session.scalar(
                select(TenantModel).where(TenantModel.api_key == api_key)
            )
            if model is None:
                return None
            return Tenant(
                id=model.id,
                name=model.name,
                api_key=model.api_key,
                created_at=model.created_at,
            )

    @staticmethod
    def _to_notification(model: NotificationModel) -> Notification:
        return Notification(
            id=model.id,
            tenant_id=model.tenant_id,
            channel=model.channel,
            recipient=model.recipient,
            template_name=model.template_name,
            variables=dict(model.variables),
            fallback_channels=list(model.fallback_channels),
            rendered_subject=model.rendered_subject,
            rendered_body=model.rendered_body,
            idempotency_key=model.idempotency_key,
            status=NotificationStatus(model.status),
            attempts=[
                DeliveryAttempt(
                    channel=a.channel,
                    success=a.success,
                    attempt_number=a.attempt_number,
                    error=a.error,
                    created_at=a.created_at,
                )
                for a in model.attempts
            ],
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _to_template(model: TemplateModel) -> Template:
        return Template(
            id=model.id,
            tenant_id=model.tenant_id,
            name=model.name,
            channel=model.channel,
            subject=model.subject,
            body=model.body,
            created_at=model.created_at,
        )

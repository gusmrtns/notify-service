"""Modelos Pydantic de requisição e resposta da API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from notify.domain.enums import ChannelType, NotificationStatus


class SendNotificationRequest(BaseModel):
    """Payload para solicitar o envio assíncrono de uma notificação."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "channel": "email",
                "recipient": "aluno@exemplo.com",
                "template": "boas-vindas",
                "variables": {"nome": "Maria"},
                "fallback_channels": ["webhook"],
            }
        }
    )

    channel: ChannelType = Field(..., description="Canal principal de entrega.")
    recipient: str = Field(..., min_length=1, description="Destinatário (e-mail, URL ou telefone).")
    template: str = Field(..., min_length=1, description="Nome do template cadastrado.")
    variables: dict[str, Any] = Field(default_factory=dict, description="Variáveis do template.")
    fallback_channels: list[ChannelType] = Field(
        default_factory=list,
        description="Canais alternativos em ordem de prioridade caso o principal falhe.",
    )


class NotificationCreatedResponse(BaseModel):
    """Resposta imediata (202 Accepted) ao enfileirar uma notificação."""

    id: str
    status: NotificationStatus
    channel: str
    created_at: datetime


class DeliveryAttemptResponse(BaseModel):
    """Detalhes de uma tentativa individual de entrega."""

    channel: str
    success: bool
    attempt_number: int
    error: str | None = None
    created_at: datetime


class NotificationDetailResponse(BaseModel):
    """Representação completa de uma notificação e seu histórico de tentativas."""

    id: str
    channel: str
    recipient: str
    template_name: str
    status: NotificationStatus
    rendered_subject: str
    rendered_body: str
    fallback_channels: list[str]
    attempts: list[DeliveryAttemptResponse]
    created_at: datetime
    updated_at: datetime


class CreateTemplateRequest(BaseModel):
    """Payload para criação ou atualização de um template."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "boas-vindas",
                "channel": "email",
                "subject": "Bem-vindo(a), {{ nome }}!",
                "body": "Olá {{ nome }}, sua conta foi criada com sucesso.",
            }
        }
    )

    name: str = Field(..., min_length=1, max_length=120)
    channel: ChannelType
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)


class TemplateResponse(BaseModel):
    """Representação de um template cadastrado."""

    id: str
    name: str
    channel: str
    subject: str
    body: str
    created_at: datetime


class CircuitBreakerStatusResponse(BaseModel):
    """Estado atual do Circuit Breaker de um canal."""

    state: str
    failure_count: int
    failure_threshold: int
    recovery_timeout_s: float


class ChannelStatusResponse(BaseModel):
    """Estado de um canal registrado e seu Circuit Breaker."""

    channel: str
    enabled: bool
    circuit_breaker: CircuitBreakerStatusResponse | None = None


class ChaosConfigRequest(BaseModel):
    """Configuração de taxa de falha simulada para provedores fake."""

    failure_rate: float = Field(..., ge=0.0, le=1.0)

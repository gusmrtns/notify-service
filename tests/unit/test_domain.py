"""Testes unitários do núcleo de domínio e verificação da regra de dependências."""

import ast
from pathlib import Path

from notify.domain.entities import Notification, Template, Tenant
from notify.domain.enums import ChannelType, CircuitState, NotificationStatus
from notify.domain.exceptions import CircuitOpenError, PermanentError, TransientError


def test_notification_lifecycle_transitions() -> None:
    """Valida criação, registro de tentativas e transições de status da notificação."""
    notification = Notification(
        tenant_id="tenant-1",
        channel=ChannelType.EMAIL.value,
        recipient="aluno@exemplo.com",
        template_name="boas-vindas",
        variables={"nome": "Maria"},
        fallback_channels=[ChannelType.WEBHOOK.value],
    )

    assert notification.status == NotificationStatus.PENDING
    assert notification.attempts == []

    notification.record_attempt(channel="email", success=False, attempt_number=1, error="timeout")
    assert len(notification.attempts) == 1
    assert notification.attempts[0].success is False
    assert notification.attempts[0].error == "timeout"

    notification.record_attempt(channel="webhook", success=True, attempt_number=1)
    notification.mark_fallback_sent()

    assert notification.status == NotificationStatus.FALLBACK_SENT
    assert len(notification.attempts) == 2

    notification.mark_sent()
    assert notification.status == NotificationStatus.SENT

    notification.mark_failed()
    assert notification.status == NotificationStatus.FAILED


def test_tenant_and_template_creation() -> None:
    """Garante que Tenant e Template geram IDs únicos automaticamente."""
    tenant = Tenant(name="ecommerce", api_key="key-ecommerce-123")
    template = Template(
        tenant_id=tenant.id,
        name="pedido-confirmado",
        channel="email",
        subject="Pedido {{ codigo }}",
        body="Olá {{ nome }}",
    )

    assert tenant.id
    assert template.id
    assert template.tenant_id == tenant.id


def test_domain_exceptions_hierarchy() -> None:
    """Verifica comportamento das exceções de domínio."""
    err = CircuitOpenError("sms")
    assert err.channel == "sms"
    assert "sms" in str(err)
    assert isinstance(TransientError("timeout"), Exception)
    assert isinstance(PermanentError("bad email"), Exception)
    assert CircuitState.OPEN.value == "OPEN"


def test_domain_has_no_infrastructure_or_framework_imports() -> None:
    """Regra de ouro hexagonal: o domínio não importa api, application ou infrastructure."""
    domain_dir = Path(__file__).resolve().parents[2] / "src" / "notify" / "domain"
    forbidden_prefixes = (
        "fastapi",
        "sqlalchemy",
        "pydantic",
        "httpx",
        "jinja2",
        "yaml",
        "notify.api",
        "notify.application",
        "notify.infrastructure",
    )

    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden_prefixes), (
                        f"Import proibido '{alias.name}' em {py_file.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden_prefixes), (
                    f"Import proibido '{node.module}' em {py_file.name}"
                )

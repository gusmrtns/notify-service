"""Suporte a idempotência via header Idempotency-Key."""

from fastapi import Header


def get_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str | None:
    """Extrai a chave de idempotência opcional do cabeçalho HTTP."""
    return idempotency_key

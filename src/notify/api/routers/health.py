"""Endpoints de verificação de saúde (liveness e readiness)."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from notify.api.dependencies import get_session_factory

router = APIRouter(tags=["health"])


@router.get("/health/live", summary="Verifica se o serviço está ativo")
def health_live() -> dict[str, str]:
    """Retorna status ativo da aplicação."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Verifica se o serviço e o banco estão prontos")
def health_ready(
    response: Response,
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
) -> dict[str, str]:
    """Executa uma consulta simples no banco para validar prontidão."""
    try:
        with session_factory() as session:
            session.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}

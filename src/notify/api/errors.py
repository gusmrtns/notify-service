"""Formato único de erro HTTP e handlers de exceção."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from notify.domain.exceptions import (
    ChannelNotFoundError,
    NotificationNotFoundError,
    NotifyDomainError,
    PermanentError,
    TemplateNotFoundError,
    UnauthorizedTenantError,
)


def _error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def register_exception_handlers(app: FastAPI) -> None:
    """Registra handlers globais para padronizar respostas de erro em JSON."""

    @app.exception_handler(UnauthorizedTenantError)
    async def handle_unauthorized(
        _request: Request, exc: UnauthorizedTenantError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content=_error_payload("UNAUTHORIZED", str(exc)),
        )

    @app.exception_handler(TemplateNotFoundError)
    @app.exception_handler(NotificationNotFoundError)
    @app.exception_handler(ChannelNotFoundError)
    async def handle_not_found(
        _request: Request, exc: NotifyDomainError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=_error_payload("NOT_FOUND", str(exc)),
        )

    @app.exception_handler(PermanentError)
    async def handle_permanent_error(
        _request: Request, exc: PermanentError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload("UNPROCESSABLE_ENTITY", str(exc)),
        )

    @app.exception_handler(NotifyDomainError)
    async def handle_domain_error(
        _request: Request, exc: NotifyDomainError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=_error_payload("DOMAIN_ERROR", str(exc)),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                "VALIDATION_ERROR",
                "Invalid request payload",
                details=exc.errors(),
            ),
        )

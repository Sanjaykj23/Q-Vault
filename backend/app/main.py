"""FastAPI application entrypoint, middleware, exception handlers, and health checks."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_v1_router
from app.api.v1.messages import websocket_employee_messages
from app.api.v1.security import websocket_security_stream
from app.config import get_settings
from app.core.exceptions import QVaultError
from app.core.logging import logger
from app.database import check_database_health, dispose_engine
from app.middleware.audit_middleware import AuditContextMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s (%s)...", settings.APP_NAME, settings.APP_ENV)
    yield
    await dispose_engine()
    logger.info("Q-Vault shutdown complete.")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Q-Vault API",
        description="Hybrid Quantum-Safe Digital Banking & Interbank Settlement Platform (Phase 1)",
        version=settings.APP_VERSION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Middleware execution order (outermost -> innermost)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(AuditContextMiddleware)
    app.add_middleware(RequestIDMiddleware)

    @app.exception_handler(QVaultError)
    async def qvault_error_handler(request: Request, exc: QVaultError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": exc.message,
                    "details": exc.details,
                },
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "details": {"errors": exc.errors()},
                },
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.get("/health", tags=["Health"])
    async def health() -> dict[str, object]:
        db_ok, db_msg = await check_database_health()
        return {
            "status": "healthy" if db_ok else "degraded",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "database": {"healthy": db_ok, "status": db_msg},
        }

    @app.get("/ready", tags=["Health"])
    async def readiness() -> JSONResponse:
        db_ok, db_msg = await check_database_health()
        status_code = 200 if db_ok else 503
        return JSONResponse(
            status_code=status_code,
            content={"ready": db_ok, "database": db_msg},
        )

    # Mount REST + API v1 routers
    app.include_router(api_v1_router)

    # Also mount direct /ws/* aliases alongside /api/v1/ws/* for Vite proxy convenience
    @app.websocket("/ws/messages")
    async def ws_messages_alias(websocket: WebSocket) -> None:
        await websocket_employee_messages(websocket)

    @app.websocket("/ws/security")
    async def ws_security_alias(websocket: WebSocket) -> None:
        await websocket_security_stream(websocket)

    return app


app = create_app()

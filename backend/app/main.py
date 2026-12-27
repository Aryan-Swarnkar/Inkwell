import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.rooms import router as rooms_router
from app.api.session import router as session_router
from app.core.config import Settings, get_settings
from app.core.db import (
    check_database,
    create_db_engine,
    create_session_factory,
)
from app.core.errors import AppError, DatabaseUnavailableError
from app.game.words import set_builtin_words
from app.schemas.common import (
    ErrorDetail,
    ErrorResponse,
    HealthData,
    HealthResponse,
)
from app.services.game import GameService
from app.services.rooms import RoomsService
from app.services.word_bank import load_builtin_words
from app.store import InMemoryRoomStore
from app.ws.endpoint import router as ws_router
from app.ws.manager import ConnectionManager

logger = logging.getLogger(__name__)

HTTP_ERROR_CODES = {
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
}


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await app.state.game_service.close()
    await app.state.room_store.close()
    engine: AsyncEngine = app.state.engine
    await engine.dispose()


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        headers=headers,
    )


async def _handle_app_error(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        raise exc
    return _error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
    )


async def _handle_validation_error(_request: Request, _exc: Exception) -> JSONResponse:
    return _error_response(
        status_code=422,
        code="invalid_request",
        message="Request body is invalid.",
    )


async def _handle_http_exception(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):
        raise exc
    code = HTTP_ERROR_CODES.get(exc.status_code, "http_error")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return _error_response(
        status_code=exc.status_code,
        code=code,
        message=message,
        headers=exc.headers,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    engine = create_db_engine(resolved)
    app = FastAPI(
        title="Inkwell API",
        version="0.1.0",
        lifespan=_lifespan,
    )
    app.state.settings = resolved
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    set_builtin_words(load_builtin_words())
    app.state.room_store = InMemoryRoomStore()
    app.state.connection_manager = ConnectionManager()
    app.state.game_service = GameService(
        app.state.room_store, app.state.connection_manager
    )
    app.state.rooms_service = RoomsService(
        app.state.room_store, resolved, app.state.game_service
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.include_router(session_router)
    app.include_router(rooms_router)
    app.include_router(ws_router)

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    async def health(request: Request) -> HealthResponse:
        current_settings: Settings = request.app.state.settings
        session_factory: async_sessionmaker[AsyncSession] = (
            request.app.state.session_factory
        )
        try:
            await check_database(
                session_factory,
                command_timeout=current_settings.db_command_timeout_seconds,
                health_timeout=current_settings.health_check_timeout_seconds,
            )
        except (SQLAlchemyError, OSError, TimeoutError) as exc:
            logger.warning("Health check failed: database unavailable.")
            raise DatabaseUnavailableError() from exc
        return HealthResponse(data=HealthData(status="ok", db="ok"))

    return app


app = create_app()

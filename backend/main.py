import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from alembic.util.exc import CommandError
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from backend.auth_config import AuthSettings, load_auth_settings
from backend.config import DatabaseConfigurationError, DatabaseSettings, SQLiteSettings, load_database_settings
from backend.database import DATABASE_UNAVAILABLE, database_engine
from backend.migrations import initialize_sqlite
from backend.routers.auth import router as auth_router
from backend.routers.campaign import router as campaign_router
from backend.routers.games import router as games_router
from backend.routers.health import router as health_router
from backend.routers.leaderboard import router as leaderboard_router
from backend.routers.profile import router as profile_router
from backend.security import dummy_hash
from backend.services.gameplay import GameService

logger = logging.getLogger(__name__)


def create_app(
    settings: DatabaseSettings | SQLiteSettings | None = None, *, enable_auth: bool = False,
    api_prefix: str = "", auth_loader: Callable[[], AuthSettings] | None = None,
    require_setup: Callable[[], None] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.session_factory = None
        if enable_auth:
            app.state.auth_settings = (auth_loader or load_auth_settings)()
            app.state.game_service = GameService()
            dummy_hash()
        engine = None
        try:
            configured = settings or load_database_settings()
            engine = database_engine(configured)
            if isinstance(configured, SQLiteSettings):
                initialize_sqlite(engine)
        except (CommandError, DatabaseConfigurationError, SQLAlchemyError, OSError):
            if engine is not None:
                engine.dispose()
            logger.warning("Database configuration is unavailable.")
            yield
            return

        app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        try:
            yield
        finally:
            engine.dispose()

    documentation = dict(docs_url=None, redoc_url=None, openapi_url=None) if api_prefix else {}
    app = FastAPI(title="Twenty Questions API", lifespan=lifespan, **documentation)
    app.router.redirect_slashes = not bool(api_prefix)
    app.include_router(health_router, prefix=api_prefix)
    if enable_auth:
        for router in (auth_router, campaign_router, profile_router, games_router, leaderboard_router):
            app.include_router(router, prefix=api_prefix, dependencies=[Depends(require_setup)] if require_setup else [])
        app.add_exception_handler(RequestValidationError, invalid_request)
        app.add_exception_handler(SQLAlchemyError, database_error)
        app.middleware("http")(private_responses)
    return app


async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    fields = [list(item["loc"][:-1] if item["type"] == "extra_forbidden" else item["loc"]) for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": "Invalid request.", "fields": fields})


async def database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": DATABASE_UNAVAILABLE})


async def private_responses(request: Request, call_next) -> Response:
    response = await call_next(request)
    if request.url.path == "/leaderboard" or request.url.path.startswith(("/auth/", "/profile/", "/games", "/campaign")):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


app = create_app(enable_auth=True)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8401, proxy_headers=False)

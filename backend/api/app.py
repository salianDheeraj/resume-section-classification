from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.routes.debugging import router as debugging_router
from backend.api.routes.geometry import router as geometry_router
from backend.api.routes.health import router as health_router
from backend.api.routes.processing import router as processing_router
from backend.api.routes.semantic import router as semantic_router
from backend.core.config import Settings, get_settings
from backend.workers import BackgroundJobManager


def create_app(settings: Settings | None = None) -> FastAPI:
    runtime_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        storage_layout = runtime_settings.storage_layout()
        storage_layout.ensure()
        app.state.settings = runtime_settings
        app.state.storage_layout = storage_layout
        app.state.job_manager = BackgroundJobManager(concurrency_limit=runtime_settings.background_job_limit)
        yield

    app = FastAPI(
        title=runtime_settings.app_name,
        version=runtime_settings.parser_version,
        debug=runtime_settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = runtime_settings
    app.include_router(health_router, prefix=runtime_settings.api_prefix)
    app.include_router(debugging_router)
    app.include_router(geometry_router)
    app.include_router(processing_router)
    app.include_router(semantic_router)
    return app


app = create_app()

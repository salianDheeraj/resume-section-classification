import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

# Suppress tqdm progress bars globally (e.g. from Surya OCR)
os.environ["TQDM_DISABLE"] = "1"


class EndpointFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        # Filter out high-frequency polling and debug logs to keep console clean
        if "/api/resume/status/" in msg or "/api/debug/" in msg or "/api/labeling/resumes/blocks" in msg:
            return False
        return True


# Apply the filter to the uvicorn access logger
logging.getLogger("uvicorn.access").addFilter(EndpointFilter())

from backend.api.routes.debugging import router as debugging_router
from backend.api.routes.geometry import router as geometry_router
from backend.api.routes.health import router as health_router
from backend.api.routes.processing import router as processing_router
from backend.api.routes.semantic import router as semantic_router
from backend.api.routes.labeling import router as labeling_router
from backend.api.routes.visualizer import router as visualizer_router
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
    
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.settings = runtime_settings
    app.include_router(health_router, prefix=runtime_settings.api_prefix)
    app.include_router(debugging_router)
    app.include_router(geometry_router)
    app.include_router(processing_router)
    app.include_router(semantic_router)
    app.include_router(labeling_router)
    app.include_router(visualizer_router)
    return app


app = create_app()

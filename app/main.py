from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.alerts import router as alerts_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.products import router as products_router
from app.api.statistics import router as statistics_router
from app.core.config import get_settings
from app.core.observability import (
    configure_logging,
    metrics_and_logging_middleware,
    metrics_endpoint,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    configure_logging()
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
    )
    application.middleware("http")(metrics_and_logging_middleware)
    application.add_api_route("/metrics", metrics_endpoint, methods=["GET"], tags=["observability"])
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(products_router)
    application.include_router(alerts_router)
    application.include_router(statistics_router)
    return application


app = create_app()

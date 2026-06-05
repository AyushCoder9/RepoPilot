"""FastAPI application entrypoint."""

from fastapi import FastAPI

from repopilot_api.routes.actions import router as actions_router
from repopilot_api.routes.analytics import router as analytics_router
from repopilot_api.routes.health import router as health_router
from repopilot_api.routes.repos import router as repos_router
from repopilot_api.routes.runs import router as runs_router
from repopilot_api.routes.search import router as search_router
from repopilot_api.routes.webhooks import router as webhooks_router
from repopilot_core.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RepoPilot API",
        version="0.1.0",
        docs_url="/docs" if settings.environment != "production" else None,
    )
    app.include_router(health_router)
    app.include_router(webhooks_router)
    app.include_router(actions_router)
    app.include_router(runs_router)
    app.include_router(repos_router)
    app.include_router(analytics_router)
    app.include_router(search_router)
    return app


app = create_app()

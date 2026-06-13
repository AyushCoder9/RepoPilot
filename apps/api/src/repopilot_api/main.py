"""FastAPI application entrypoint."""

from fastapi import Depends, FastAPI

from repopilot_api.deps import require_internal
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
    # Public: health (liveness) and webhooks (HMAC-verified separately).
    app.include_router(health_router)
    app.include_router(webhooks_router)
    # Dashboard data — gated behind the BFF internal key.
    gated = [Depends(require_internal)]
    app.include_router(actions_router, dependencies=gated)
    app.include_router(runs_router, dependencies=gated)
    app.include_router(repos_router, dependencies=gated)
    app.include_router(analytics_router, dependencies=gated)
    app.include_router(search_router, dependencies=gated)
    return app


app = create_app()

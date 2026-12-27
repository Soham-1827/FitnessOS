from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from sqlalchemy import text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import gym, ingest, insights, logs, planning
from app.api.deps import Db
from app.config import AppConfig, get_config
from app.errors import UnexpectedErrorMiddleware, install_error_handlers
from app.schemas.common import Envelope, ErrorEnvelope
from app.security import BodyLimitMiddleware, LocalOnlyMiddleware


def create_app(config: AppConfig | None = None) -> FastAPI:
    config = config or get_config()
    app = FastAPI(
        title="Fitness OS API",
        version="0.1.0",
        responses={422: {"model": ErrorEnvelope}},
        generate_unique_id_function=_operation_id,
    )
    install_error_handlers(app)

    for router in (insights.router, logs.router, gym.router, planning.router, ingest.router):
        app.include_router(router, prefix="/api")

    @app.get("/api/health", tags=["system"])
    def health(db: Db) -> Envelope[str]:
        db.execute(text("SELECT 1"))
        return Envelope(data="ok")

    # Last added runs first: Host check, CORS, crash handling, the local-only gate, the size cap.
    app.add_middleware(BodyLimitMiddleware, config=config)
    app.add_middleware(LocalOnlyMiddleware, config=config)
    app.add_middleware(UnexpectedErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.hosts)
    return app


def _operation_id(route: APIRoute) -> str:
    return route.name


app = create_app()

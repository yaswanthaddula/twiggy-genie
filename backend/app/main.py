from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.api import (
    agent_router,
    auth_router,
    cart_router,
    eval_router,
    orders_router,
    restaurants_router,
)
from app.config import get_settings
from app.database import get_db
from app.mcp import create_mcp_asgi_app, mcp_server, set_db_override_resolver


class HealthResponse(BaseModel):
    """Response model for the backend health check."""

    status: str
    service: str
    phase: str


def create_app() -> FastAPI:
    """Create and configure the FastAPI application and mounted MCP server."""
    settings = get_settings()
    if settings.app_env.lower() == "production":
        if settings.database_url.startswith("sqlite"):
            raise RuntimeError(
                "SQLite is not permitted in production. Configure a PostgreSQL DATABASE_URL."
            )
        if settings.jwt_secret_key == "dev-insecure-secret-change-in-production":
            raise RuntimeError(
                "Insecure default JWT_SECRET_KEY is not permitted in production."
            )

    mcp_asgi = create_mcp_asgi_app()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp_server.session_manager.run():
            yield

    is_prod = settings.app_env.lower() == "production"
    fastapi_app = FastAPI(
        title=settings.app_name,
        description="Backend API and MCP Server for Twiggy Genie — Your food. Your preferences. Your AI.",
        version="0.7.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
    )

    set_db_override_resolver(lambda: fastapi_app.dependency_overrides.get(get_db))

    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    fastapi_app.include_router(auth_router)
    fastapi_app.include_router(eval_router)
    fastapi_app.include_router(restaurants_router)
    fastapi_app.include_router(cart_router)
    fastapi_app.include_router(orders_router)
    fastapi_app.include_router(agent_router)

    @fastapi_app.get("/health", response_model=HealthResponse, tags=["System"])
    async def health_check() -> HealthResponse:
        """Confirm that the FastAPI backend is running."""
        return HealthResponse(
            status="ok",
            service="twiggy-genie-backend",
            phase="phase-4-mcp-server",
        )

    # Mount Streamable HTTP MCP server at exact /mcp endpoint
    fastapi_app.mount("/", mcp_asgi)
    return fastapi_app


app = create_app()

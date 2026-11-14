import os
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.app.api.v1.endpoints import (
    approval,
    auth,
    bridge,
    connectors,
    creative,
    creator_brain,
    devices,
    edl,
    health,
    highlights,
    media,
    missions,
    models,
    monitoring,
    projects,
    render,
    skills,
    social,
    system,
    transcripts,
    ultron_core,
    agent_runtime,
    memory,
    kingdom,
    universal_access,
    skill_kingdom,
    command_centre,
    production_hardening,
)
from backend.app.core.config import settings
from backend.app.core.logging import get_logger, set_correlation_id
from backend.app.db.models import Base
from backend.app.db.migrations import run_sqlite_migrations
from backend.app.db.session import engine
from backend.app.modules.bridge.mcp_adapter import create_bridge_mcp_server
from mcp.server.transport_security import TransportSecuritySettings

logger = get_logger("creator_os.api")

# Official MCP Streamable HTTP Server Setup
bridge_mcp_server = create_bridge_mcp_server()
bridge_mcp_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=[
        "127.0.0.1:*",
        "localhost:*",
        "testserver",
        "127.0.0.1",
        "localhost",
    ],
)
bridge_mcp_app = bridge_mcp_server.streamable_http_app(
    streamable_http_path="/",
    transport_security=bridge_mcp_security,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.APP_ENV.lower() in {"production", "prod"}:
        if settings.DEBUG:
            raise RuntimeError("DEBUG must be disabled in production.")
        if settings.SESSION_SECRET == "creator_os_default_insecure_dev_session_secret_change_me_32b":
            raise RuntimeError("SESSION_SECRET must be set to a unique production secret.")
        if (
            not os.getenv("CREATOR_CONNECTORS_SECRET_KEY")
            and settings.SECRET_ENCRYPTION_KEY == "creator_os_encryption_key_32bytes_sample_dev!"
        ):
            raise RuntimeError("Set CREATOR_CONNECTORS_SECRET_KEY or SECRET_ENCRYPTION_KEY before production startup.")
    # Startup: Ensure tables exist
    logger.info("Initializing CREATOR OS Backend Application...")
    Base.metadata.create_all(bind=engine)
    run_sqlite_migrations(engine)
    os.makedirs(settings.LOCAL_STORAGE_DIR, exist_ok=True)
    logger.info(f"Local media storage initialized at {settings.LOCAL_STORAGE_DIR}")
    sm = bridge_mcp_server.session_manager
    sm._has_started = False
    async with sm.run():
        yield
    logger.info("Shutting down CREATOR OS Backend Application...")




app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Professional bilingual AI entertainment production platform API",
    lifespan=lifespan
)

# Correlation ID Middleware
@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    corr_id = request.headers.get("X-Correlation-ID") or f"corr_{uuid.uuid4().hex[:12]}"
    set_correlation_id(corr_id)
    request.state.correlation_id = corr_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = corr_id
    return response


# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception Handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
            "path": request.url.path
        }
    )


# Mount v1 Routers
app.include_router(health.router, prefix=settings.API_PREFIX)
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(projects.router, prefix=settings.API_PREFIX)
app.include_router(media.router, prefix=f"{settings.API_PREFIX}/media", tags=["media"])
app.include_router(transcripts.router, prefix=f"{settings.API_PREFIX}/transcripts", tags=["transcripts"])
app.include_router(highlights.router, prefix=f"{settings.API_PREFIX}/highlights", tags=["highlights"])
app.include_router(edl.router, prefix=f"{settings.API_PREFIX}/edl", tags=["edl"])
app.include_router(render.router, prefix=f"{settings.API_PREFIX}/render", tags=["render"])
app.include_router(approval.router, prefix=f"{settings.API_PREFIX}/approval", tags=["approval"])
app.include_router(social.router, prefix=f"{settings.API_PREFIX}/social", tags=["social"])
app.include_router(creative.router, prefix=f"{settings.API_PREFIX}/creative", tags=["creative"])
app.include_router(devices.router, prefix=f"{settings.API_PREFIX}/devices", tags=["devices"])
app.include_router(creator_brain.router, prefix=settings.API_PREFIX)
app.include_router(monitoring.router, prefix=settings.API_PREFIX)
app.include_router(system.router, prefix=settings.API_PREFIX)
app.include_router(bridge.router, prefix=f"{settings.API_PREFIX}/bridge")
app.include_router(missions.router, prefix=f"{settings.API_PREFIX}/missions", tags=["missions"])
app.include_router(connectors.router, prefix=f"{settings.API_PREFIX}/connectors", tags=["connectors"])
app.include_router(skills.router, prefix=f"{settings.API_PREFIX}/skills", tags=["skills"])
app.include_router(models.router, prefix=f"{settings.API_PREFIX}/models", tags=["models"])
app.include_router(ultron_core.router, prefix=f"{settings.API_PREFIX}/core", tags=["core"])
app.include_router(agent_runtime.router, prefix=f"{settings.API_PREFIX}/agent_runtime", tags=["agent_runtime"])
app.include_router(memory.router, prefix=f"{settings.API_PREFIX}/memory", tags=["memory"])
app.include_router(kingdom.router, prefix=f"{settings.API_PREFIX}/kingdom", tags=["kingdom"])
app.include_router(universal_access.router, prefix=f"{settings.API_PREFIX}/access", tags=["universal_access"])
app.include_router(skill_kingdom.router, prefix=f"{settings.API_PREFIX}/skill-kingdom", tags=["skill_kingdom"])
app.include_router(command_centre.router, prefix=f"{settings.API_PREFIX}/command-centre", tags=["command_centre"])
app.include_router(production_hardening.router, prefix=f"{settings.API_PREFIX}/hardening", tags=["production_hardening"])

# Mount Official MCP Streamable HTTP Application
app.mount("/mcp", bridge_mcp_app)



@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs_url": "/docs",
        "health_url": f"{settings.API_PREFIX}/health"
    }

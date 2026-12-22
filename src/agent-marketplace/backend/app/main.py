"""Agent Marketplace backend — the Backend-for-Frontend (BFF) service.

Mediates every interaction between the React frontend and the Kubernetes/
OpenShift API: verifies Keycloak tokens, resolves per-user namespaces, and
executes agent lifecycle operations on their behalf (PRD section 4).
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import catalog, deployments, llm_config, namespace

settings = get_settings()

app = FastAPI(
    title="Agent Marketplace API",
    description="Backend-for-Frontend service mediating agent catalog, deployment, and namespace operations.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # No cookie-based auth is used (the frontend sends a Bearer token), so
    # credentialed CORS isn't needed — this also lets CORS_ORIGINS safely
    # include "*" for quick demos without browsers rejecting the wildcard.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(catalog.router, prefix="/api/v1")
app.include_router(deployments.router, prefix="/api/v1")
app.include_router(namespace.router, prefix="/api/v1")
app.include_router(llm_config.router, prefix="/api/v1")


@app.get("/healthz", tags=["health"])
def healthz() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}

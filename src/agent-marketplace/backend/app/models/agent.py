"""Catalog schemas — mirrors the ConfigMap YAML shape defined in PRD section 3.2."""
from typing import Literal

from pydantic import BaseModel, Field


class AgentEnvSpec(BaseModel):
    required: list[str] = Field(default_factory=list)
    optional: list[str] = Field(default_factory=list)


class AgentDeploymentSpec(BaseModel):
    type: Literal["helm", "k8s"] = "k8s"

    # Helm-based deployment
    chart_repository: str | None = Field(default=None, alias="chartRepository")
    chart_name: str | None = Field(default=None, alias="chartName")
    chart_version: str | None = Field(default=None, alias="chartVersion")

    # K8s-manifest based deployment
    image: str | None = None
    port: int = 8080

    # Whether the backend actually knows how to auto-deploy this agent today.
    # Only OpenClaw has a real, tested Helm chart wired into the backend
    # (see _deploy_openclaw in deployment_service.py); other catalog entries
    # currently ship placeholder chartRepository/image values as examples of
    # the schema shape, not working deployment targets. Defaults to False so
    # newly-added catalog entries fail safe (frontend shows a "not yet
    # available" notice) instead of silently attempting — and failing — a
    # real deployment.
    auto_deploy_supported: bool = Field(default=False, alias="autoDeploySupported")

    model_config = {"populate_by_name": True}


class AgentCatalogEntry(BaseModel):
    id: str
    display_name: str = Field(alias="displayName")
    description: str = ""
    logo: str | None = None
    labels: list[str] = Field(default_factory=list)
    deployment: AgentDeploymentSpec
    env: AgentEnvSpec = Field(default_factory=AgentEnvSpec)
    # ClawHub skill slugs (e.g. "seo-content-writer") to pre-install onto the
    # agent's PVC before its first start — see _deploy_openclaw in
    # deployment_service.py and the install-skills init container in
    # helm/openclaw/templates/openclaw-deployment.yaml. Empty for
    # agents that ship with no pre-installed skills (e.g. openclaw-standard).
    skills: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class CatalogResponse(BaseModel):
    agents: list[AgentCatalogEntry]

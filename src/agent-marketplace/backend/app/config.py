"""Centralized application settings.

Every environment-specific value (Keycloak endpoints, cluster behavior,
catalog source, dev-mode credentials) is read from the environment so the
same container image can be deployed unmodified to any cluster — only the
Helm values / `.env` file differ between environments.
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Environment
    # Defaults to production so a deployment that forgets APP_ENV keeps real
    # Keycloak verification; development (auth bypass) must be opted into.
    app_env: Literal["development", "production"] = "production"

    # Server
    host: str = "0.0.0.0"
    port: int = 8080
    cors_origins: str = "http://localhost:3000"

    # Keycloak
    keycloak_url: str = "http://localhost:8180"
    keycloak_realm: str = "agent-marketplace"
    keycloak_client_id: str = "agent-marketplace-backend"
    keycloak_client_secret: str = ""

    # Kubernetes / OpenShift
    k8s_in_cluster: bool = False
    k8s_namespace_prefix: str = "agent-user-"
    k8s_managed_label_key: str = "agent.marketplace/managed"
    k8s_managed_label_value: str = "true"
    k8s_route_base_domain: str = ""

    # Helm-based agent deployment (e.g. OpenClaw — see app/services/deployment_service.py).
    # `helm_binary` lets ops point at wherever the `helm` CLI is installed in
    # the runtime image, since the base S2I image has no guarantee of
    # shipping it. `agent_charts_dir`, if set, overrides where per-agent Helm
    # charts (helm/agents/<name>) are read from; leave blank for local dev,
    # where it's resolved relative to this repo checkout. Once the backend
    # runs as a standalone OpenShift pod (built via S2I from just `backend/`,
    # not the full repo), this must be set to wherever the chart is baked
    # into the image or mounted — the code itself does not assume a fixed
    # filesystem layout beyond this setting.
    helm_binary: str = "helm"
    agent_charts_dir: str = ""

    # OpenClaw auto-deploy (see _deploy_openclaw in deployment_service.py):
    # oauth2-proxy only lets a user's OpenClaw instance through if their
    # Keycloak email matches an entry in `allowedEmails`. The backend derives
    # that email as `{username}@{openclaw_email_domain}`, so this must match
    # whatever email domain the target Keycloak realm's users actually have
    # (e.g. the playbook's helm/keycloak seeds alice/bob as @openclaw.local).
    openclaw_email_domain: str = "openclaw.local"

    # Secret for the shared `openclaw-proxy` Keycloak client every OpenClaw
    # instance's oauth2-proxy authenticates as — must match whatever secret
    # is registered for that client in the target realm (see
    # helm/keycloak/values.yaml realm.openclawClient.clientSecret). This is
    # intentionally the ONE shared secret in the OpenClaw auto-deploy path
    # (all instances use the same Keycloak client); the per-session cookie
    # secret is generated fresh for every deployment in _deploy_openclaw
    # instead of being configured here, since it needs no such coordination.
    openclaw_client_secret: str = ""

    # MLflow tracking URL for OpenClaw agent tracing — the in-cluster
    # tracing proxy from helm/templates/mlflow/, not a raw MLflow server
    # (see _deploy_openclaw in deployment_service.py). Blank disables
    # tracing — no mlflow values are injected into the OpenClaw Helm release.
    mlflow_tracking_uri: str = ""

    # Internal-registry path of the custom OpenClaw image with the MLflow
    # tracing plugin pre-baked (see openshift/openclaw.Dockerfile). Blank
    # leaves the OpenClaw sub-chart's own default (raw upstream image) in
    # place — every agent then re-installs the plugin from scratch at pod
    # startup instead of using the pre-built one.
    openclaw_image: str = ""

    # Catalog
    catalog_source: Literal["local", "configmap"] = "local"
    catalog_file_path: str = "./catalog.yaml"
    catalog_configmap_name: str = "agent-catalog-registry"
    catalog_configmap_namespace: str = "agent-marketplace"
    catalog_configmap_key: str = "catalog.yaml"

    # Per-user LLM provider config (see app/services/llm_config_service.py).
    # One ConfigMap named f"{llm_config_name_prefix}{username}" per user, in
    # this namespace (the backend's own, not the user's per-user namespace —
    # only the backend SA needs to read it, and it must exist independently
    # of whether the user's own namespace has been provisioned yet). Lets
    # the Deploy Wizard skip asking for LLM_API_KEY/LLM_API_BASE/
    # LLM_MODEL_ID/LLM_MODEL_NAME when an admin has pre-provisioned one.
    llm_config_namespace: str = "agent-marketplace"
    llm_config_name_prefix: str = "llm-config-"

    # Dev mode
    dev_token: str = "dev-token"
    dev_user: str = "developer"
    dev_user_email: str = "developer@example.com"
    dev_user_roles: str = "agent-marketplace-user"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "development"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def dev_role_list(self) -> list[str]:
        return [role.strip() for role in self.dev_user_roles.split(",") if role.strip()]

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.keycloak_url.rstrip('/')}/realms/{self.keycloak_realm}"

    @property
    def keycloak_jwks_uri(self) -> str:
        return f"{self.keycloak_issuer}/protocol/openid-connect/certs"


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Per-user LLM provider configuration, stored as ConfigMaps so the Deploy
Wizard doesn't have to ask every user for LLM_API_KEY/LLM_API_BASE/
LLM_MODEL_ID/LLM_MODEL_NAME on every OpenClaw deployment.

Convention: one ConfigMap named f"{settings.llm_config_name_prefix}{username}"
(e.g. "llm-config-alice") per user, living in the backend's own namespace
(settings.llm_config_namespace) — not the user's per-user namespace, since
only the backend's ServiceAccount ever reads it, and it must be readable
independently of whether that user's namespace has been provisioned yet.

Provisioning these ConfigMaps is an admin/ops action (not exposed via any
API here) — see docs/configuration.md. A user with no ConfigMap simply falls
back to typing the LLM_* fields into the Deploy Wizard themselves, so this
feature is additive and never blocks a deploy.
"""
from kubernetes.client.exceptions import ApiException

from app.config import Settings
from app.k8s.client import K8sClients

# Keys expected in the ConfigMap's `data`, matching the env var names the
# OpenClaw catalog entry declares in catalog.yaml (env.required/env.optional)
# — see _deploy_openclaw in deployment_service.py, which is the only
# consumer of the full env dict this module returns.
LLM_ENV_KEYS = ["LLM_API_KEY", "LLM_API_BASE", "LLM_MODEL_ID", "LLM_MODEL_NAME"]


def _configmap_name(settings: Settings, username: str) -> str:
    return f"{settings.llm_config_name_prefix}{username}"


def get_llm_env(clients: K8sClients, settings: Settings, username: str) -> dict[str, str] | None:
    """Returns the LLM_* env vars for this user to merge into a deployment
    request, or None if no (usable) ConfigMap exists — callers must treat
    None as "fall back to whatever the caller already supplied", not as an
    error, since most users may simply not have one provisioned."""
    try:
        cm = clients.core_v1.read_namespaced_config_map(
            name=_configmap_name(settings, username),
            namespace=settings.llm_config_namespace,
        )
    except ApiException as exc:
        if exc.status == 404:
            return None
        # Any other cluster hiccup (transient 5xx, timeout, etc.) — treat
        # the same as "not configured" rather than failing the whole
        # deploy over what's meant to be a convenience feature.
        return None

    data = cm.data or {}
    if not data.get("LLM_API_KEY"):
        return None
    return {key: data[key] for key in LLM_ENV_KEYS if key in data}


def get_llm_config_summary(clients: K8sClients, settings: Settings, username: str) -> dict | None:
    """Read-only summary for the frontend's API Keys page. Deliberately
    omits the raw LLM_API_KEY value — only reports whether one is set."""
    env = get_llm_env(clients, settings, username)
    if env is None:
        return None
    return {
        "modelId": env.get("LLM_MODEL_ID", ""),
        "modelName": env.get("LLM_MODEL_NAME", ""),
        "apiBase": env.get("LLM_API_BASE", ""),
        "hasApiKey": bool(env.get("LLM_API_KEY")),
    }

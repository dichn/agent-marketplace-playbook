"""Loads the agent catalog from a local YAML file (dev) or a ConfigMap (in-cluster).

The catalog is intentionally treated as *external data*: swapping in a new
set of agents for a different environment/demo never requires a code change,
only a different `catalog.yaml` or ConfigMap payload (see docs/catalog-authoring.md).
"""
import yaml
from fastapi import HTTPException, status
from kubernetes.client.exceptions import ApiException

from app.config import Settings
from app.k8s.client import ClusterUnavailableError, get_k8s_clients
from app.models.agent import AgentCatalogEntry


def _parse_catalog_yaml(raw_yaml: str) -> list[AgentCatalogEntry]:
    data = yaml.safe_load(raw_yaml) or {}
    agents = data.get("agents", [])
    return [AgentCatalogEntry.model_validate(agent) for agent in agents]


def _load_from_file(settings: Settings) -> list[AgentCatalogEntry]:
    try:
        with open(settings.catalog_file_path, encoding="utf-8") as f:
            return _parse_catalog_yaml(f.read())
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Catalog file not found: {settings.catalog_file_path}",
        ) from exc


def _load_from_configmap(settings: Settings) -> list[AgentCatalogEntry]:
    try:
        clients = get_k8s_clients()
    except ClusterUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    try:
        cm = clients.core_v1.read_namespaced_config_map(
            name=settings.catalog_configmap_name,
            namespace=settings.catalog_configmap_namespace,
        )
    except ApiException as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read catalog ConfigMap '{settings.catalog_configmap_name}': {exc.reason}",
        ) from exc

    raw_yaml = (cm.data or {}).get(settings.catalog_configmap_key)
    if raw_yaml is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"ConfigMap '{settings.catalog_configmap_name}' missing key '{settings.catalog_configmap_key}'",
        )
    return _parse_catalog_yaml(raw_yaml)


def load_catalog(settings: Settings) -> list[AgentCatalogEntry]:
    if settings.catalog_source == "configmap":
        return _load_from_configmap(settings)
    return _load_from_file(settings)


def get_agent_or_404(settings: Settings, agent_id: str) -> AgentCatalogEntry:
    for agent in load_catalog(settings):
        if agent.id == agent_id:
            return agent
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown agent id '{agent_id}'")

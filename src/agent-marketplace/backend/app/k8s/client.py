"""Kubernetes client factory.

Per PRD section 4.3, the backend must transparently support two connection
strategies selected via `K8S_IN_CLUSTER`:

- In-cluster: uses the ServiceAccount token OpenShift mounts automatically.
- Local development: uses the developer's `~/.kube/config`, so switching
  clusters is as simple as changing the active `oc`/`kubectl` context.
"""
from dataclasses import dataclass
from functools import lru_cache

from kubernetes import client, config
from kubernetes.client import ApiClient
from kubernetes.client.exceptions import ApiException

from app.config import Settings, get_settings

ROUTE_GROUP = "route.openshift.io"
ROUTE_VERSION = "v1"


class ClusterUnavailableError(Exception):
    """Raised when the backend cannot reach the Kubernetes/OpenShift API."""


@dataclass
class K8sClients:
    api_client: ApiClient
    core_v1: client.CoreV1Api
    apps_v1: client.AppsV1Api
    custom_objects: client.CustomObjectsApi
    supports_routes: bool


def _load_config(settings: Settings) -> None:
    if settings.k8s_in_cluster:
        config.load_incluster_config()
    else:
        config.load_kube_config()


def _detect_route_support(core_v1: client.CoreV1Api) -> bool:
    """Best-effort check for the OpenShift Route API (absent on vanilla K8s)."""
    try:
        api_client = ApiClient()
        apis_api = client.ApisApi(api_client)
        groups = apis_api.get_api_versions().groups
        return any(g.name == ROUTE_GROUP for g in groups)
    except ApiException:
        return False
    except Exception:
        return False


@lru_cache
def get_k8s_clients() -> K8sClients:
    settings = get_settings()
    try:
        _load_config(settings)
    except Exception as exc:  # noqa: BLE001 - surfaced to caller as a clear 503
        raise ClusterUnavailableError(
            f"Unable to load Kubernetes configuration ({'in-cluster' if settings.k8s_in_cluster else 'kubeconfig'}): {exc}"
        ) from exc

    api_client = ApiClient()
    core_v1 = client.CoreV1Api(api_client)
    apps_v1 = client.AppsV1Api(api_client)
    custom_objects = client.CustomObjectsApi(api_client)

    return K8sClients(
        api_client=api_client,
        core_v1=core_v1,
        apps_v1=apps_v1,
        custom_objects=custom_objects,
        supports_routes=_detect_route_support(core_v1),
    )


def reset_k8s_clients_cache() -> None:
    """Used by tests / dev-mode reload to force re-reading kube config."""
    get_k8s_clients.cache_clear()

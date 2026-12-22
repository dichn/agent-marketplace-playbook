"""Provisions the dedicated, isolated namespace for each authenticated user."""
from kubernetes.client import V1Namespace, V1ObjectMeta
from kubernetes.client.exceptions import ApiException

from app.config import Settings
from app.k8s.client import K8sClients


def namespace_exists(clients: K8sClients, namespace: str) -> bool:
    try:
        clients.core_v1.read_namespace(name=namespace)
        return True
    except ApiException as exc:
        if exc.status == 404:
            return False
        raise


def create_namespace(settings: Settings, clients: K8sClients, namespace: str) -> bool:
    """Idempotently provisions the namespace. Returns True if newly created."""
    if namespace_exists(clients, namespace):
        return False

    body = V1Namespace(
        metadata=V1ObjectMeta(
            name=namespace,
            labels={
                settings.k8s_managed_label_key: settings.k8s_managed_label_value,
                "agent.marketplace/kind": "user-namespace",
            },
        )
    )
    try:
        clients.core_v1.create_namespace(body=body)
        return True
    except ApiException as exc:
        if exc.status == 409:
            # Created concurrently by another request — treat as success.
            return False
        raise

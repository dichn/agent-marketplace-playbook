"""User namespace provisioning — PRD section 3.4.

Validates the exact status-code contract from the PRD ("Returns 200 OK if
ready, or 404 Not Found if initialization is required") and that creation
is idempotent.
"""
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException

from app.k8s.client import K8sClients
from tests.conftest import real_cluster


def test_namespace_status_returns_200_when_ready(client: TestClient, mock_k8s_clients: K8sClients) -> None:
    mock_k8s_clients.core_v1.read_namespace.return_value = None  # no exception raised -> namespace exists

    response = client.get("/api/v1/user/namespace/status")

    assert response.status_code == 200
    body = response.json()
    assert body == {"namespace": "agent-user-developer", "ready": True}


def test_namespace_status_returns_404_when_not_provisioned(client: TestClient, mock_k8s_clients: K8sClients) -> None:
    mock_k8s_clients.core_v1.read_namespace.side_effect = ApiException(status=404)

    response = client.get("/api/v1/user/namespace/status")

    assert response.status_code == 404
    assert "does not exist yet" in response.json()["detail"]


def test_namespace_create_provisions_when_missing(client: TestClient, mock_k8s_clients: K8sClients) -> None:
    mock_k8s_clients.core_v1.read_namespace.side_effect = ApiException(status=404)

    response = client.post("/api/v1/user/namespace/create")

    assert response.status_code == 200
    body = response.json()
    assert body == {"namespace": "agent-user-developer", "created": True}

    mock_k8s_clients.core_v1.create_namespace.assert_called_once()
    created_body = mock_k8s_clients.core_v1.create_namespace.call_args.kwargs["body"]
    assert created_body.metadata.name == "agent-user-developer"
    assert created_body.metadata.labels["agent.marketplace/managed"] == "true"


def test_namespace_create_is_idempotent_when_already_exists(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    mock_k8s_clients.core_v1.read_namespace.return_value = None  # exists already

    response = client.post("/api/v1/user/namespace/create")

    assert response.status_code == 200
    assert response.json() == {"namespace": "agent-user-developer", "created": False}
    mock_k8s_clients.core_v1.create_namespace.assert_not_called()


def test_namespace_endpoints_return_503_when_cluster_unavailable(
    client: TestClient, monkeypatch
) -> None:
    import app.routers.namespace as namespace_router
    from app.k8s.client import ClusterUnavailableError

    def _raise_unavailable():
        raise ClusterUnavailableError("Unable to load Kubernetes configuration (kubeconfig): no context")

    monkeypatch.setattr(namespace_router, "get_k8s_clients", _raise_unavailable)

    response = client.get("/api/v1/user/namespace/status")
    assert response.status_code == 503


@real_cluster
def test_namespace_create_against_real_cluster(dev_settings) -> None:
    """Opt-in smoke test: provisions (and leaves behind) a real namespace.

    Run with: TEST_REAL_CLUSTER=1 pytest tests/test_namespace.py -k real_cluster
    against a KUBECONFIG context where the current user is allowed to create
    namespaces (or in-cluster with the ClusterRole from helm/templates/backend/clusterrole.yaml).
    """
    from app.k8s.client import get_k8s_clients, reset_k8s_clients_cache
    from app.services.namespace_service import create_namespace, namespace_exists

    reset_k8s_clients_cache()
    clients = get_k8s_clients()
    namespace = "agent-user-pytest-real-cluster-smoke-test"

    create_namespace(dev_settings, clients, namespace)
    assert namespace_exists(clients, namespace)

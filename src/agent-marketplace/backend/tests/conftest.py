"""Shared pytest fixtures for backend integration tests.

Every test runs with `APP_ENV=development` (dev-mode auth bypass, per
backend/app/auth/dependencies.py) and a mocked `K8sClients` unless a test
opts into the real-cluster marker below — no real Keycloak or Kubernetes
cluster is required to run the default suite.
"""
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client import (
    V1Container,
    V1Deployment,
    V1DeploymentSpec,
    V1DeploymentStatus,
    V1LabelSelector,
    V1ObjectMeta,
    V1PodSpec,
    V1PodTemplateSpec,
)

os.environ.setdefault("APP_ENV", "development")

import app.routers.deployments as deployments_router  # noqa: E402
import app.routers.llm_config as llm_config_router  # noqa: E402
import app.routers.namespace as namespace_router  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.k8s.client import K8sClients  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402

FIXTURES_DIR = Path(__file__).parent / "fixtures"

DEV_TOKEN = "dev-token"
DEV_USER = "developer"

# Set to "1" (with a valid KUBECONFIG/in-cluster context) to also run tests
# marked `@real_cluster` against an actual Kubernetes/OpenShift cluster.
real_cluster = pytest.mark.skipif(
    os.environ.get("TEST_REAL_CLUSTER") != "1",
    reason="Set TEST_REAL_CLUSTER=1 with a valid KUBECONFIG to run real-cluster tests",
)


@pytest.fixture
def dev_settings() -> Settings:
    """Development-mode settings pointed at the local test fixture catalog."""
    return Settings(
        app_env="development",
        catalog_source="local",
        catalog_file_path=str(FIXTURES_DIR / "catalog.yaml"),
        dev_user=DEV_USER,
        dev_token=DEV_TOKEN,
        k8s_namespace_prefix="agent-user-",
    )


@pytest.fixture
def prod_settings() -> Settings:
    """Production-mode settings — real Keycloak verification is required."""
    return Settings(
        app_env="production",
        catalog_source="local",
        catalog_file_path=str(FIXTURES_DIR / "catalog.yaml"),
        k8s_namespace_prefix="agent-user-",
    )


@pytest.fixture
def mock_k8s_clients() -> K8sClients:
    """A `K8sClients` whose API objects are `MagicMock`s — no cluster needed."""
    return K8sClients(
        api_client=MagicMock(),
        core_v1=MagicMock(),
        apps_v1=MagicMock(),
        custom_objects=MagicMock(),
        supports_routes=False,
    )


@pytest.fixture
def client(dev_settings: Settings, mock_k8s_clients: K8sClients, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """A TestClient wired up for dev-mode auth + mocked K8s, with a bearer token set.

    Individual tests can still override `mock_k8s_clients`'s mock methods
    (e.g. `client.app.dependency_overrides`, or reaching into the
    `mock_k8s_clients` fixture directly) to assert specific calls / raise
    specific `ApiException`s per scenario.
    """
    fastapi_app.dependency_overrides[get_settings] = lambda: dev_settings
    monkeypatch.setattr(deployments_router, "get_k8s_clients", lambda: mock_k8s_clients)
    monkeypatch.setattr(namespace_router, "get_k8s_clients", lambda: mock_k8s_clients)
    monkeypatch.setattr(llm_config_router, "get_k8s_clients", lambda: mock_k8s_clients)

    with TestClient(fastapi_app) as test_client:
        test_client.headers.update({"Authorization": f"Bearer {DEV_TOKEN}"})
        yield test_client

    fastapi_app.dependency_overrides.clear()


def make_fake_deployment(
    *,
    name: str,
    namespace: str,
    owner: str,
    agent_id: str,
    replicas: int = 1,
    ready_replicas: int = 1,
) -> V1Deployment:
    """Builds a realistic `V1Deployment` object for mocking K8s API responses.

    Using the real kubernetes client model classes (rather than a bare
    MagicMock) means the service layer's attribute access
    (`deployment.metadata.labels`, `deployment.status.ready_replicas`, ...)
    behaves exactly as it would against a real cluster.
    """
    labels = {
        "agent.marketplace/managed": "true",
        "agent.marketplace/agent-id": agent_id,
        "agent.marketplace/deployment-name": name,
        "agent.marketplace/owner": owner,
    }
    return V1Deployment(
        metadata=V1ObjectMeta(
            name=name,
            namespace=namespace,
            labels=labels,
            creation_timestamp=datetime.now(timezone.utc),
        ),
        spec=V1DeploymentSpec(
            replicas=replicas,
            selector=V1LabelSelector(match_labels={"agent.marketplace/deployment-name": name}),
            template=V1PodTemplateSpec(
                metadata=V1ObjectMeta(labels={"agent.marketplace/deployment-name": name}),
                spec=V1PodSpec(containers=[V1Container(name="agent", image="placeholder:latest")]),
            ),
        ),
        status=V1DeploymentStatus(ready_replicas=ready_replicas, conditions=[]),
    )


@pytest.fixture
def fake_deployment_factory() -> Callable[..., V1Deployment]:
    return make_fake_deployment

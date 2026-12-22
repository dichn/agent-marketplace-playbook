"""Deployment CRUD + lifecycle — PRD section 3.3.4.2.

Covers the "Deploy" and "Manage" steps of the PRD user workflow (section
2.4): creating an agent instance, listing only the caller's own deployments,
and performing Stop/Restart/Delete lifecycle actions — all scoped to the
caller's namespace and enforced via the `agent.marketplace/owner` label.
"""
import subprocess
from typing import Callable
from unittest.mock import MagicMock

import pytest
import yaml
from fastapi.testclient import TestClient
from kubernetes.client import V1Deployment
from kubernetes.client.exceptions import ApiException

from app.k8s.client import K8sClients

DEV_USER = "developer"
NAMESPACE = "agent-user-developer"


# --- Create: k8s-manifest deployment engine -----------------------------------

def test_create_deployment_k8s_type_success(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment]
) -> None:
    fake = fake_deployment_factory(
        name="test-agent-k8s", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.post("/api/v1/deployments", json={"agentId": "test-agent-k8s", "env": {}})

    assert response.status_code == 201
    body = response.json()
    assert body["agentId"] == "test-agent-k8s"
    assert body["name"] == "test-agent-k8s"
    assert body["owner"] == DEV_USER
    assert body["status"] == "Running"

    mock_k8s_clients.apps_v1.create_namespaced_deployment.assert_called_once()
    create_kwargs = mock_k8s_clients.apps_v1.create_namespaced_deployment.call_args.kwargs
    assert create_kwargs["namespace"] == NAMESPACE
    created_deployment = create_kwargs["body"]
    assert created_deployment.metadata.labels["agent.marketplace/owner"] == DEV_USER
    assert created_deployment.metadata.labels["agent.marketplace/agent-id"] == "test-agent-k8s"

    mock_k8s_clients.core_v1.create_namespaced_service.assert_called_once()


def test_create_deployment_missing_required_env_returns_422(client: TestClient) -> None:
    response = client.post("/api/v1/deployments", json={"agentId": "test-agent-helm", "env": {}})

    assert response.status_code == 422
    assert "MODEL_API_KEY" in response.json()["detail"]


def test_create_deployment_unknown_agent_returns_404(client: TestClient) -> None:
    response = client.post("/api/v1/deployments", json={"agentId": "does-not-exist", "env": {}})

    assert response.status_code == 404


def test_create_deployment_conflict_when_already_exists(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    mock_k8s_clients.apps_v1.create_namespaced_deployment.side_effect = ApiException(status=409, reason="Conflict")

    response = client.post("/api/v1/deployments", json={"agentId": "test-agent-k8s", "env": {}})

    assert response.status_code == 409


# --- Create: helm deployment engine (subprocess mocked) -----------------------

def test_create_deployment_helm_type_success(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_helm_run = MagicMock(return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_run)

    fake = fake_deployment_factory(
        name="test-agent-helm", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-helm"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.post(
        "/api/v1/deployments", json={"agentId": "test-agent-helm", "env": {"MODEL_API_KEY": "secret-value"}}
    )

    assert response.status_code == 201
    assert response.json()["agentId"] == "test-agent-helm"

    fake_helm_run.assert_called_once()
    helm_cmd = fake_helm_run.call_args.args[0]
    assert helm_cmd[:3] == ["helm", "upgrade", "--install"]
    assert "test-agent" in helm_cmd  # chart name
    assert "--namespace" in helm_cmd and NAMESPACE in helm_cmd


def test_create_deployment_merges_llm_config_from_configmap_when_caller_omits_it(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When the caller doesn't supply LLM_API_KEY (the simplified Deploy
    Wizard flow), and a per-user llm-config-<username> ConfigMap exists,
    its values get merged into the env passed to the deploy engine --
    without overriding whatever the caller *did* explicitly supply."""
    fake_helm_run = MagicMock(return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_run)

    fake_cm = MagicMock()
    fake_cm.data = {
        "LLM_API_KEY": "sk-from-configmap",
        "LLM_API_BASE": "https://inference-gateway.example.com/v1",
        "LLM_MODEL_ID": "redhataiqwen25-7b-instruct-fp8",
        "LLM_MODEL_NAME": "Qwen 2.5 7B Instruct (RHOAI)",
    }
    mock_k8s_clients.core_v1.read_namespaced_config_map.return_value = fake_cm

    fake = fake_deployment_factory(
        name="test-agent-helm", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-helm"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.post(
        "/api/v1/deployments", json={"agentId": "test-agent-helm", "env": {"MODEL_API_KEY": "secret-value"}}
    )

    assert response.status_code == 201

    call_kwargs = mock_k8s_clients.core_v1.read_namespaced_config_map.call_args.kwargs
    assert call_kwargs["name"] == f"llm-config-{DEV_USER}"

    fake_helm_run.assert_called_once()
    helm_cmd = fake_helm_run.call_args.args[0]
    values_path = helm_cmd[helm_cmd.index("-f") + 1]
    with open(values_path) as f:
        values = yaml.safe_load(f)
    # The caller's own env is preserved...
    assert values["env"]["MODEL_API_KEY"] == "secret-value"
    # ...and the ConfigMap's LLM_* values are merged in alongside it.
    assert values["env"]["LLM_API_KEY"] == "sk-from-configmap"
    assert values["env"]["LLM_MODEL_ID"] == "redhataiqwen25-7b-instruct-fp8"


def test_create_deployment_caller_supplied_llm_api_key_takes_precedence_over_configmap(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If the caller explicitly supplies LLM_API_KEY, the ConfigMap is never
    even consulted -- explicit input always wins."""
    fake_helm_run = MagicMock(return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_run)

    fake = fake_deployment_factory(
        name="test-agent-helm", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-helm"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.post(
        "/api/v1/deployments",
        json={
            "agentId": "test-agent-helm",
            "env": {"MODEL_API_KEY": "secret-value", "LLM_API_KEY": "sk-explicit-from-caller"},
        },
    )

    assert response.status_code == 201
    mock_k8s_clients.core_v1.read_namespaced_config_map.assert_not_called()

    helm_cmd = fake_helm_run.call_args.args[0]
    values_path = helm_cmd[helm_cmd.index("-f") + 1]
    with open(values_path) as f:
        values = yaml.safe_load(f)
    assert values["env"]["LLM_API_KEY"] == "sk-explicit-from-caller"


def test_create_deployment_helm_type_failure_returns_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_helm_run = MagicMock(
        return_value=subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="chart not found")
    )
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_run)

    response = client.post(
        "/api/v1/deployments", json={"agentId": "test-agent-helm", "env": {"MODEL_API_KEY": "secret-value"}}
    )

    assert response.status_code == 500
    assert "chart not found" in response.json()["detail"]


# --- List ----------------------------------------------------------------------

def test_list_deployments_filters_to_caller_owned_only(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment]
) -> None:
    mine = fake_deployment_factory(name="mine", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s")
    someone_elses = fake_deployment_factory(
        name="not-mine", namespace=NAMESPACE, owner="other-user", agent_id="test-agent-k8s"
    )
    # First call = user namespace (returns test data), second call = agents namespace (returns empty)
    mock_k8s_clients.apps_v1.list_namespaced_deployment.side_effect = [
        MagicMock(items=[mine, someone_elses]),
        MagicMock(items=[]),
    ]

    response = client.get("/api/v1/deployments")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["name"] == "mine"
    assert body[0]["owner"] == DEV_USER


def test_list_deployments_empty_namespace_returns_empty_list(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    mock_k8s_clients.apps_v1.list_namespaced_deployment.side_effect = ApiException(status=404)

    response = client.get("/api/v1/deployments")

    assert response.status_code == 200
    assert response.json() == []


# --- Lifecycle: stop / restart / delete ----------------------------------------

def test_stop_deployment_scales_to_zero(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment]
) -> None:
    fake = fake_deployment_factory(name="my-agent", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s")
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.patch("/api/v1/deployments/my-agent", json={"action": "stop"})

    assert response.status_code == 200
    mock_k8s_clients.apps_v1.patch_namespaced_deployment_scale.assert_called_once()
    scale_kwargs = mock_k8s_clients.apps_v1.patch_namespaced_deployment_scale.call_args.kwargs
    assert scale_kwargs["name"] == "my-agent"
    assert scale_kwargs["namespace"] == NAMESPACE
    assert scale_kwargs["body"]["spec"]["replicas"] == 0


def test_restart_deployment_bumps_replicas_and_sets_restart_annotation(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment]
) -> None:
    fake = fake_deployment_factory(name="my-agent", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s")
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.patch("/api/v1/deployments/my-agent", json={"action": "restart"})

    assert response.status_code == 200
    mock_k8s_clients.apps_v1.patch_namespaced_deployment.assert_called_once()
    patch_kwargs = mock_k8s_clients.apps_v1.patch_namespaced_deployment.call_args.kwargs
    assert patch_kwargs["body"]["spec"]["replicas"] == 1
    annotations = patch_kwargs["body"]["spec"]["template"]["metadata"]["annotations"]
    assert "kubectl.kubernetes.io/restartedAt" in annotations


def test_delete_deployment_removes_deployment_and_service(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Not a Helm release — `helm list` returns an empty match, so the plain
    # K8s-manifest deletion path below should be exercised.
    fake_helm_list = MagicMock(return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr=""))
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_list)

    fake = fake_deployment_factory(name="my-agent", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s")
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.delete("/api/v1/deployments/my-agent")

    assert response.status_code == 204
    mock_k8s_clients.apps_v1.delete_namespaced_deployment.assert_called_once_with(
        name="my-agent", namespace=NAMESPACE
    )
    mock_k8s_clients.core_v1.delete_namespaced_service.assert_called_once_with(
        name="my-agent", namespace=NAMESPACE
    )


def test_delete_deployment_tolerates_already_deleted_service(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_helm_list = MagicMock(return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr=""))
    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_helm_list)

    fake = fake_deployment_factory(name="my-agent", namespace=NAMESPACE, owner=DEV_USER, agent_id="test-agent-k8s")
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake
    mock_k8s_clients.core_v1.delete_namespaced_service.side_effect = ApiException(status=404)

    response = client.delete("/api/v1/deployments/my-agent")

    # Best-effort cleanup — a missing Service must not fail the whole delete.
    assert response.status_code == 204


def test_delete_deployment_uses_helm_uninstall_for_helm_releases(
    client: TestClient,
    mock_k8s_clients: K8sClients,
    fake_deployment_factory: Callable[..., V1Deployment],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Helm-deployed agents (e.g. OpenClaw) must be removed via `helm uninstall`
    so chart-templated Secrets/ConfigMaps/Route are cleaned up too, not just
    the Deployment — plus best-effort PVC cleanup for per-user data."""
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[1] == "list":
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout='[{"name": "openclaw-alice"}]', stderr="")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr("app.services.deployment_service.subprocess.run", fake_run)

    fake = fake_deployment_factory(
        name="openclaw-alice", namespace=NAMESPACE, owner=DEV_USER, agent_id="openclaw-standard"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = fake

    response = client.delete("/api/v1/deployments/openclaw-alice")

    assert response.status_code == 204
    assert any(cmd[1] == "uninstall" and "openclaw-alice" in cmd for cmd in calls)
    mock_k8s_clients.apps_v1.delete_namespaced_deployment.assert_not_called()
    mock_k8s_clients.core_v1.delete_namespaced_persistent_volume_claim.assert_called_once_with(
        name="openclaw-alice-data", namespace=NAMESPACE
    )


# --- Ownership guard -------------------------------------------------------------

@pytest.mark.parametrize("action", ["stop", "restart"])
def test_patch_on_non_owned_deployment_returns_404(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment], action: str
) -> None:
    other_owners_deployment = fake_deployment_factory(
        name="someone-elses-agent", namespace=NAMESPACE, owner="other-user", agent_id="test-agent-k8s"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = other_owners_deployment

    response = client.patch("/api/v1/deployments/someone-elses-agent", json={"action": action})

    assert response.status_code == 404
    mock_k8s_clients.apps_v1.patch_namespaced_deployment_scale.assert_not_called()
    mock_k8s_clients.apps_v1.patch_namespaced_deployment.assert_not_called()


def test_delete_on_non_owned_deployment_returns_404(
    client: TestClient, mock_k8s_clients: K8sClients, fake_deployment_factory: Callable[..., V1Deployment]
) -> None:
    other_owners_deployment = fake_deployment_factory(
        name="someone-elses-agent", namespace=NAMESPACE, owner="other-user", agent_id="test-agent-k8s"
    )
    mock_k8s_clients.apps_v1.read_namespaced_deployment.return_value = other_owners_deployment

    response = client.delete("/api/v1/deployments/someone-elses-agent")

    assert response.status_code == 404
    mock_k8s_clients.apps_v1.delete_namespaced_deployment.assert_not_called()


def test_get_on_nonexistent_deployment_returns_404(client: TestClient, mock_k8s_clients: K8sClients) -> None:
    mock_k8s_clients.apps_v1.read_namespaced_deployment.side_effect = ApiException(status=404)

    response = client.get("/api/v1/deployments/does-not-exist")

    assert response.status_code == 404


# --- Cluster unavailable ----------------------------------------------------------

def test_deployments_endpoints_return_503_when_cluster_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.routers.deployments as deployments_router
    from app.k8s.client import ClusterUnavailableError

    def _raise_unavailable():
        raise ClusterUnavailableError("Unable to load Kubernetes configuration (kubeconfig): no context")

    monkeypatch.setattr(deployments_router, "get_k8s_clients", _raise_unavailable)

    response = client.get("/api/v1/deployments")
    assert response.status_code == 503

"""Per-user LLM provider configuration — see app/services/llm_config_service.py.

Covers the read-only `GET /api/v1/user/llm-config` endpoint (used by the
frontend's API Keys page and to decide whether the Deploy Wizard can hide
its LLM_* fields) and the never-expose-the-raw-key contract.
"""
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from unittest.mock import MagicMock

from app.k8s.client import K8sClients

DEV_USER = "developer"


def test_llm_config_returns_summary_when_configmap_exists(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    fake_cm = MagicMock()
    fake_cm.data = {
        "LLM_API_KEY": "sk-should-never-appear-in-response",
        "LLM_API_BASE": "https://inference-gateway.example.com/v1",
        "LLM_MODEL_ID": "redhataiqwen25-7b-instruct-fp8",
        "LLM_MODEL_NAME": "Qwen 2.5 7B Instruct (RHOAI)",
    }
    mock_k8s_clients.core_v1.read_namespaced_config_map.return_value = fake_cm

    response = client.get("/api/v1/user/llm-config")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "modelId": "redhataiqwen25-7b-instruct-fp8",
        "modelName": "Qwen 2.5 7B Instruct (RHOAI)",
        "apiBase": "https://inference-gateway.example.com/v1",
        "hasApiKey": True,
    }
    # The raw key must never be serialized into the response.
    assert "sk-should-never-appear-in-response" not in response.text

    call_kwargs = mock_k8s_clients.core_v1.read_namespaced_config_map.call_args.kwargs
    assert call_kwargs["name"] == f"llm-config-{DEV_USER}"
    assert call_kwargs["namespace"] == "agent-marketplace"


def test_llm_config_returns_null_when_configmap_missing(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    mock_k8s_clients.core_v1.read_namespaced_config_map.side_effect = ApiException(status=404)

    response = client.get("/api/v1/user/llm-config")

    assert response.status_code == 200
    assert response.json() is None


def test_llm_config_returns_null_when_configmap_has_no_api_key(
    client: TestClient, mock_k8s_clients: K8sClients
) -> None:
    """A ConfigMap that exists but is missing/blank LLM_API_KEY is treated
    as "not configured" -- the Deploy Wizard must fall back to manual
    fields rather than silently deploying without credentials."""
    fake_cm = MagicMock()
    fake_cm.data = {"LLM_API_KEY": "", "LLM_MODEL_ID": "some-model"}
    mock_k8s_clients.core_v1.read_namespaced_config_map.return_value = fake_cm

    response = client.get("/api/v1/user/llm-config")

    assert response.status_code == 200
    assert response.json() is None

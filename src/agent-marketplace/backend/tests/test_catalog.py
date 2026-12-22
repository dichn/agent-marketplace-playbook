"""GET /api/v1/catalog — PRD section 3.3.4.1.

Covers the "Discover" step of the PRD user workflow (section 2.4): the
catalog must load every configured agent and gracefully report a clear
error if its data source is misconfigured.
"""
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app as fastapi_app


def test_get_catalog_returns_all_fixture_agents(client: TestClient) -> None:
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200

    body = response.json()
    agent_ids = {agent["id"] for agent in body["agents"]}
    assert agent_ids == {"test-agent-helm", "test-agent-k8s"}


def test_get_catalog_agent_shape_matches_schema(client: TestClient) -> None:
    response = client.get("/api/v1/catalog")
    agents = {agent["id"]: agent for agent in response.json()["agents"]}

    helm_agent = agents["test-agent-helm"]
    assert helm_agent["displayName"] == "Test Helm Agent"
    assert helm_agent["deployment"]["type"] == "helm"
    assert helm_agent["deployment"]["chartName"] == "test-agent"
    assert helm_agent["env"]["required"] == ["MODEL_API_KEY"]

    k8s_agent = agents["test-agent-k8s"]
    assert k8s_agent["deployment"]["type"] == "k8s"
    assert k8s_agent["deployment"]["image"] == "quay.io/example/test-agent:1.0.0"
    assert k8s_agent["env"]["required"] == []


def test_get_catalog_requires_auth_header_absent_is_still_ok_in_dev(client: TestClient) -> None:
    # Dev mode is intentionally permissive (see test_auth.py) — this simply
    # re-confirms the catalog endpoint itself doesn't add extra restrictions.
    client.headers.pop("Authorization", None)
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200


def test_get_catalog_missing_file_returns_500_with_clear_detail(dev_settings: Settings) -> None:
    broken_settings = dev_settings.model_copy(update={"catalog_file_path": "/nonexistent/catalog.yaml"})
    fastapi_app.dependency_overrides[get_settings] = lambda: broken_settings
    try:
        with TestClient(fastapi_app) as broken_client:
            broken_client.headers.update({"Authorization": "Bearer dev-token"})
            response = broken_client.get("/api/v1/catalog")
            assert response.status_code == 500
            assert "Catalog file not found" in response.json()["detail"]
    finally:
        fastapi_app.dependency_overrides.clear()

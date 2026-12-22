"""Auth verification and namespace-derivation tests.

Covers PRD section 3.1 (auth mediation) and section 3.4 (deterministic
namespace naming) without requiring a real Keycloak instance.
"""
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import app.routers.deployments as deployments_router
import app.routers.namespace as namespace_router
from app.auth.namespace import namespace_for_user, sanitize_identifier
from app.config import Settings, get_settings
from app.k8s.client import K8sClients
from app.main import app as fastapi_app


# --- Namespace sanitization (pure unit tests, no HTTP) -----------------------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("John.Doe@Corp", "john-doe-corp"),
        ("Simple", "simple"),
        ("  spaced.out  ", "spaced-out"),
        ("---leading-and-trailing---", "leading-and-trailing"),
        ("", "user"),
        ("@@@@", "user"),  # entirely invalid chars collapse to nothing -> falls back to "user"
    ],
)
def test_sanitize_identifier(raw: str, expected: str) -> None:
    assert sanitize_identifier(raw) == expected


def test_sanitize_identifier_truncates_to_40_chars() -> None:
    long_value = "a" * 100
    assert len(sanitize_identifier(long_value)) == 40


def test_namespace_for_user_prefers_preferred_username() -> None:
    settings = Settings(k8s_namespace_prefix="agent-user-")
    namespace = namespace_for_user(settings, subject="abc-123-subject", preferred_username="John.Doe@Corp")
    assert namespace == "agent-user-john-doe-corp"


def test_namespace_for_user_falls_back_to_subject_when_no_preferred_username() -> None:
    settings = Settings(k8s_namespace_prefix="agent-user-")
    namespace = namespace_for_user(settings, subject="XYZ-Subject", preferred_username=None)
    assert namespace == "agent-user-xyz-subject"


# --- Dev-mode auth bypass (via HTTP) ------------------------------------------

def test_dev_mode_accepts_configured_dev_token(client: TestClient) -> None:
    # `client` fixture already sends `Authorization: Bearer dev-token`.
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200


def test_dev_mode_accepts_any_bearer_token(client: TestClient) -> None:
    client.headers.update({"Authorization": "Bearer totally-arbitrary-token"})
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200


def test_dev_mode_accepts_missing_token(client: TestClient) -> None:
    client.headers.pop("Authorization", None)
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200


# --- Production-mode enforcement ----------------------------------------------

def test_production_mode_rejects_missing_token(prod_settings: Settings) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: prod_settings
    try:
        with TestClient(fastapi_app) as prod_client:
            response = prod_client.get("/api/v1/catalog")
            assert response.status_code == 401
    finally:
        fastapi_app.dependency_overrides.clear()


def test_production_mode_rejects_invalid_token(prod_settings: Settings) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: prod_settings
    try:
        with TestClient(fastapi_app) as prod_client:
            prod_client.headers.update({"Authorization": "Bearer not-a-real-jwt"})
            response = prod_client.get("/api/v1/catalog")
            assert response.status_code == 401
    finally:
        fastapi_app.dependency_overrides.clear()


# --- Namespace scoping is applied to every mediated request -------------------

def test_deployments_are_listed_from_the_caller_derived_namespace(
    prod_settings: Settings, mock_k8s_clients: K8sClients, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even without dev-mode, listing deployments must use the namespace
    derived from the token's identity claims — never a client-supplied value."""
    from jose import jwt

    monkeypatch.setattr(deployments_router, "get_k8s_clients", lambda: mock_k8s_clients)
    monkeypatch.setattr(namespace_router, "get_k8s_clients", lambda: mock_k8s_clients)

    fake_claims = {"sub": "abc-123", "preferred_username": "Jane.Smith", "realm_access": {"roles": []}}
    monkeypatch.setattr("app.auth.dependencies.verify_token", lambda settings, token: fake_claims)

    mock_k8s_clients.apps_v1.list_namespaced_deployment = MagicMock(return_value=MagicMock(items=[]))

    fastapi_app.dependency_overrides[get_settings] = lambda: prod_settings
    try:
        with TestClient(fastapi_app) as prod_client:
            prod_client.headers.update({"Authorization": "Bearer irrelevant-since-verify_token-is-mocked"})
            response = prod_client.get("/api/v1/deployments")
            assert response.status_code == 200

        first_call_kwargs = mock_k8s_clients.apps_v1.list_namespaced_deployment.call_args_list[0][1]
        assert first_call_kwargs["namespace"] == "agent-user-jane-smith"
    finally:
        fastapi_app.dependency_overrides.clear()

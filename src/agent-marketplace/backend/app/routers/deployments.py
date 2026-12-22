"""Deployment lifecycle endpoints — PRD section 3.3.4.2.

Every operation is scoped to the caller's own namespace and deployments they
own (enforced via the `agent.marketplace/owner` label), regardless of what
namespace/id is guessed or supplied — see app/services/deployment_service.py.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth.dependencies import CurrentUser
from app.config import Settings, get_settings
from app.k8s.client import ClusterUnavailableError, K8sClients, get_k8s_clients
from app.models.deployment import (
    CreateDeploymentRequest,
    DeploymentSummary,
    PatchDeploymentRequest,
    DeploymentAction,
)
from app.services import deployment_service
from app.services.catalog_service import get_agent_or_404
from fastapi import HTTPException

router = APIRouter(prefix="/deployments", tags=["deployments"])


def _k8s_clients_or_503() -> K8sClients:
    try:
        return get_k8s_clients()
    except ClusterUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("", response_model=list[DeploymentSummary])
def list_deployments(
    user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> list[DeploymentSummary]:
    clients = _k8s_clients_or_503()
    return deployment_service.list_deployments(settings, clients, user.namespace, user.username)


@router.post("", response_model=DeploymentSummary, status_code=status.HTTP_201_CREATED)
def create_deployment(
    request: CreateDeploymentRequest,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeploymentSummary:
    clients = _k8s_clients_or_503()
    agent = get_agent_or_404(settings, request.agent_id)
    return deployment_service.create_deployment(
        settings, clients, agent, request, owner=user.username, namespace=user.namespace,
    )


@router.get("/{deployment_id}", response_model=DeploymentSummary)
def get_deployment(
    deployment_id: str, user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> DeploymentSummary:
    clients = _k8s_clients_or_503()
    return deployment_service.get_deployment(settings, clients, user.namespace, deployment_id, user.username)


@router.patch("/{deployment_id}", response_model=DeploymentSummary)
def patch_deployment(
    deployment_id: str,
    request: PatchDeploymentRequest,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeploymentSummary:
    clients = _k8s_clients_or_503()
    if request.action == DeploymentAction.STOP:
        deployment_service.stop_deployment(clients, user.namespace, deployment_id, user.username)
    else:
        deployment_service.restart_deployment(clients, user.namespace, deployment_id, user.username)
    return deployment_service.get_deployment(settings, clients, user.namespace, deployment_id, user.username)


@router.delete("/{deployment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deployment(
    deployment_id: str, user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> None:
    clients = _k8s_clients_or_503()
    deployment_service.delete_deployment(settings, clients, user.namespace, deployment_id, user.username)

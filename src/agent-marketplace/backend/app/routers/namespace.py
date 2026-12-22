"""User namespace provisioning endpoints — PRD section 3.4."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import CurrentUser
from app.config import Settings, get_settings
from app.k8s.client import ClusterUnavailableError, get_k8s_clients
from app.models.namespace import NamespaceCreateResponse, NamespaceStatusResponse
from app.services.namespace_service import create_namespace, namespace_exists

router = APIRouter(prefix="/user/namespace", tags=["namespace"])


@router.get("/status", response_model=NamespaceStatusResponse)
def get_namespace_status(user: CurrentUser) -> NamespaceStatusResponse:
    """Returns 200 if the namespace is ready, 404 if it still needs provisioning."""
    try:
        clients = get_k8s_clients()
    except ClusterUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    if not namespace_exists(clients, user.namespace):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Namespace '{user.namespace}' does not exist yet; call POST /create to provision it",
        )
    return NamespaceStatusResponse(namespace=user.namespace, ready=True)


@router.post("/create", response_model=NamespaceCreateResponse)
def post_create_namespace(
    user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> NamespaceCreateResponse:
    try:
        clients = get_k8s_clients()
    except ClusterUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    created = create_namespace(settings, clients, user.namespace)
    return NamespaceCreateResponse(namespace=user.namespace, created=created)

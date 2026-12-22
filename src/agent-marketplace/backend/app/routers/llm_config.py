"""Per-user LLM provider configuration endpoint.

Lets the frontend show a read-only "API Keys" page and lets the Deploy
Wizard know whether it can skip asking the user for LLM_API_KEY/LLM_API_BASE/
LLM_MODEL_ID/LLM_MODEL_NAME (see app/services/llm_config_service.py).
"""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependencies import CurrentUser
from app.config import Settings, get_settings
from app.k8s.client import ClusterUnavailableError, get_k8s_clients
from app.models.llm_config import LlmConfigResponse
from app.services import llm_config_service

router = APIRouter(prefix="/user/llm-config", tags=["llm-config"])


@router.get("", response_model=LlmConfigResponse | None)
def get_llm_config(
    user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> LlmConfigResponse | None:
    """Returns null (not an error) when the cluster is unreachable or the
    user has no ConfigMap provisioned — the Deploy Wizard falls back to
    manual fields either way, so this endpoint never needs to 503."""
    try:
        clients = get_k8s_clients()
    except ClusterUnavailableError:
        return None

    summary = llm_config_service.get_llm_config_summary(clients, settings, user.username)
    if summary is None:
        return None
    return LlmConfigResponse(**summary)

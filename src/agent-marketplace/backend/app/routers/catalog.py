"""GET /api/v1/catalog — PRD section 3.3.4.1."""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependencies import CurrentUser
from app.config import Settings, get_settings
from app.models.agent import CatalogResponse
from app.services.catalog_service import load_catalog

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("", response_model=CatalogResponse)
def get_catalog(_user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]) -> CatalogResponse:
    return CatalogResponse(agents=load_catalog(settings))

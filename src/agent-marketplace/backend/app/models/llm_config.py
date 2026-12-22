"""Per-user LLM provider configuration schema — see app/services/llm_config_service.py."""
from pydantic import BaseModel, Field


class LlmConfigResponse(BaseModel):
    """Read-only summary exposed to the frontend. Never includes the raw
    API key — only whether one is configured — since this is served to the
    browser for display on the API Keys page."""

    model_id: str = Field(alias="modelId")
    model_name: str = Field(alias="modelName")
    api_base: str = Field(alias="apiBase")
    has_api_key: bool = Field(alias="hasApiKey")

    # protected_namespaces=() — "model_id"/"model_name" collide with
    # Pydantic's reserved "model_" prefix (used for its own model_dump() etc.
    # methods) but are the natural names here, so opt out of that check.
    model_config = {"populate_by_name": True, "protected_namespaces": ()}

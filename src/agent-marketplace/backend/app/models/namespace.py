"""Namespace provisioning schemas — PRD section 3.4."""
from pydantic import BaseModel


class NamespaceStatusResponse(BaseModel):
    namespace: str
    ready: bool


class NamespaceCreateResponse(BaseModel):
    namespace: str
    created: bool

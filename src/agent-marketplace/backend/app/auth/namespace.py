"""Deterministic mapping from a Keycloak identity claim to a K8s namespace."""
import re

from app.config import Settings

_INVALID_CHARS = re.compile(r"[^a-z0-9-]")
_LEADING_TRAILING_DASHES = re.compile(r"^-+|-+$")


def sanitize_identifier(identifier: str) -> str:
    """Sanitize an arbitrary identity claim into an RFC 1123 label.

    Lowercases, replaces any character outside [a-z0-9-] with '-', collapses
    the result to be DNS-compatible, and truncates to fit within K8s'
    63-character label/name limit once combined with the namespace prefix.
    """
    value = identifier.strip().lower()
    value = _INVALID_CHARS.sub("-", value)
    value = _LEADING_TRAILING_DASHES.sub("", value)
    if not value:
        value = "user"
    return value[:40]


def namespace_for_user(settings: Settings, subject: str, preferred_username: str | None) -> str:
    """Derive the user's dedicated namespace name.

    Prefers the human-readable `preferred_username` claim (falls back to the
    OIDC `sub` claim) per PRD section 3.4.
    """
    identifier = preferred_username or subject
    return f"{settings.k8s_namespace_prefix}{sanitize_identifier(identifier)}"

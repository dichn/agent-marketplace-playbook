"""Keycloak JWT verification.

The frontend acquires tokens directly from Keycloak (OAuth 2.0 + PKCE). The
backend's only responsibility is to *verify* those tokens on every request —
it never issues or stores credentials itself. See docs/configuration.md for
the security rationale.
"""
import time

import httpx
from jose import jwt
from jose.exceptions import JWTError

from app.config import Settings


class TokenVerificationError(Exception):
    """Raised when a bearer token fails signature/claim verification."""


class _JWKSCache:
    """Caches Keycloak's public signing keys to avoid a network call per request."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl_seconds = ttl_seconds
        self._keys: dict | None = None
        self._fetched_at: float = 0.0

    def get(self, jwks_uri: str) -> dict:
        now = time.time()
        if self._keys is None or (now - self._fetched_at) > self._ttl_seconds:
            response = httpx.get(jwks_uri, timeout=5.0)
            response.raise_for_status()
            self._keys = response.json()
            self._fetched_at = now
        return self._keys


_jwks_cache = _JWKSCache()


def verify_token(settings: Settings, token: str) -> dict:
    """Verify a Keycloak-issued access token and return its decoded claims.

    Validates signature (against Keycloak's JWKS), expiry, and issuer. The
    audience check is intentionally relaxed here since Keycloak access tokens
    commonly carry `aud: account`; fine-grained authorization is handled via
    realm/client roles instead.
    """
    try:
        jwks = _jwks_cache.get(settings.keycloak_jwks_uri)
        unverified_header = jwt.get_unverified_header(token)
        key = next((k for k in jwks["keys"] if k["kid"] == unverified_header["kid"]), None)
        if key is None:
            raise TokenVerificationError("No matching JWKS key for token")

        claims = jwt.decode(
            token,
            key,
            algorithms=[unverified_header.get("alg", "RS256")],
            issuer=settings.keycloak_issuer,
            options={"verify_aud": False},
        )
        return claims
    except JWTError as exc:
        raise TokenVerificationError(str(exc)) from exc
    except httpx.HTTPError as exc:
        raise TokenVerificationError(f"Failed to fetch Keycloak JWKS: {exc}") from exc

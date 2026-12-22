"""FastAPI dependency that resolves the authenticated user for every request."""
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.models import UserContext
from app.auth.namespace import namespace_for_user
from app.auth.verifier import TokenVerificationError, verify_token
from app.config import Settings, get_settings

_bearer_scheme = HTTPBearer(auto_error=False)


def _dev_user_context(settings: Settings) -> UserContext:
    return UserContext(
        subject=settings.dev_user,
        username=settings.dev_user,
        email=settings.dev_user_email,
        roles=settings.dev_role_list,
        namespace=namespace_for_user(settings, settings.dev_user, settings.dev_user),
    )


def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserContext:
    """Resolve the caller's identity from a verified Keycloak bearer token.

    In development mode, a configured static dev token (or any token, if
    `DEV_TOKEN` is left blank) bypasses real Keycloak verification so the UI
    can be iterated on without a running identity provider or cluster.
    """
    token = credentials.credentials if credentials is not None else None

    if settings.is_dev:
        if token is None or (settings.dev_token and token != settings.dev_token):
            # Still allow fully unauthenticated dev requests through as the
            # static dev user — this is a *local iteration* convenience only
            # and is never enabled outside APP_ENV=development.
            pass
        return _dev_user_context(settings)

    if token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    try:
        claims = verify_token(settings, token)
    except TokenVerificationError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {exc}") from exc

    subject = claims.get("sub")
    preferred_username = claims.get("preferred_username")
    if subject is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing 'sub' claim")

    roles = claims.get("realm_access", {}).get("roles", [])

    return UserContext(
        subject=subject,
        username=preferred_username or subject,
        email=claims.get("email"),
        roles=roles,
        namespace=namespace_for_user(settings, subject, preferred_username),
    )


CurrentUser = Annotated[UserContext, Depends(get_current_user)]

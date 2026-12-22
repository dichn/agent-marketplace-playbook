"""Auth-related data structures shared across the app."""
from pydantic import BaseModel


class UserContext(BaseModel):
    """Identity of the authenticated caller, derived from a verified JWT.

    This is the single source of truth the rest of the backend uses to
    determine *who* is calling and *which* namespace their resources live in.
    """

    subject: str
    username: str
    email: str | None = None
    roles: list[str] = []
    namespace: str

"""Dependency-injection providers: DB session, auth, RBAC guards, rate limiter."""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import Role, decode_access_token, role_satisfies
from app.db.base import get_db
from app.db.repositories import UserRepository

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.default_rate_limit])


class CurrentUser:
    def __init__(self, sub: str, role: str):
        self.sub = sub
        self.role = role


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token"
        )
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_access_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )
    email = payload.get("sub")
    user = UserRepository(db).get_by_email(email) if email else None
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown user")
    return CurrentUser(sub=email, role=payload.get("role", user.role))


def require_role(required: Role) -> Callable[..., CurrentUser]:
    """RBAC guard factory. Usage: Depends(require_role(Role.ANALYST))."""

    def _guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not role_satisfies(user.role, required):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role >= {required.value}",
            )
        return user

    return _guard


def verify_run_access(authorization: str | None = Header(default=None)) -> None:
    """Optional API-key gate for POST /api/run.

    The mandated UI shell sends no auth header, so this is open by default
    (RUN_API_KEY empty). Set RUN_API_KEY to require `Authorization: Bearer <key>`.
    """
    if not settings.run_api_key:
        return
    expected = f"Bearer {settings.run_api_key}"
    if authorization != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid run key")

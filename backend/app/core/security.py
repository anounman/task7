"""Authentication & authorization: password hashing, JWT, RBAC roles."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


class Role(str, Enum):
    ADMIN = "admin"
    MARKETING_MANAGER = "marketing_manager"
    ANALYST = "analyst"
    EXECUTIVE = "executive"
    READ_ONLY = "read_only"


# Role -> permission scopes. Higher roles inherit broadly; enforced per-route.
ROLE_HIERARCHY: dict[Role, int] = {
    Role.READ_ONLY: 0,
    Role.EXECUTIVE: 1,
    Role.ANALYST: 2,
    Role.MARKETING_MANAGER: 3,
    Role.ADMIN: 4,
}


def _to_72_bytes(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes; truncate explicitly to avoid errors.
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_to_72_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_to_72_bytes(plain), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )
    payload = {"sub": subject, "role": role, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:  # pragma: no cover - thin wrapper
        raise ValueError("Invalid token") from exc


def role_satisfies(actual: str, required: Role) -> bool:
    try:
        return ROLE_HIERARCHY[Role(actual)] >= ROLE_HIERARCHY[required]
    except (KeyError, ValueError):
        return False

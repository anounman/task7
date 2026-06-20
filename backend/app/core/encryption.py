"""Field-level encryption for PII at rest (GDPR).

Uses Fernet (AES-128-CBC + HMAC). The key is derived from settings.encryption_key
or, if absent, deterministically from secret_key so the demo works without extra
config. In production, set ENCRYPTION_KEY to a generated Fernet key.
"""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _derive_key() -> bytes:
    if settings.encryption_key:
        return settings.encryption_key.encode()
    digest = hashlib.sha256(settings.secret_key.encode()).digest()
    return base64.urlsafe_b64encode(digest)


_fernet = Fernet(_derive_key())


def encrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet.encrypt(value.encode()).decode()


def decrypt(token: str | None) -> str | None:
    if token is None:
        return None
    try:
        return _fernet.decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        # Value was stored unencrypted (e.g. legacy / seed). Return as-is.
        return token

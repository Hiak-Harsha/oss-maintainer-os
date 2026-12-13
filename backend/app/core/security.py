"""Security primitives: token encryption, webhook verification, and 4-tier permissions."""

import hashlib
import hmac
from enum import StrEnum

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings


class ActionLevel(StrEnum):
    """Four-level action permission model for governance and AI agents."""

    OBSERVE = "observe"
    RECOMMEND = "recommend"
    PREPARE = "prepare"
    EXECUTE = "execute"


class TokenVault:
    """Encrypts and decrypts GitHub tokens at rest using Fernet."""

    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode("utf-8"))

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("Failed to decrypt stored credential") from exc


def get_token_vault(settings: Settings = Depends(get_settings)) -> TokenVault:
    return TokenVault(settings.encryption_key)


def verify_github_signature(payload_body: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify GitHub X-Hub-Signature-256 HMAC signature."""
    if not secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = (
        "sha256=" + hmac.new(secret.encode("utf-8"), payload_body, hashlib.sha256).hexdigest()
    )
    return hmac.compare_digest(expected, signature_header)


def require_action_permission(level: ActionLevel, approved: bool = False) -> None:
    """Enforce that EXECUTE actions cannot run without explicit maintainer approval."""
    if level == ActionLevel.EXECUTE and not approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Execute-level operations require explicit maintainer approval.",
        )


def get_current_actor(
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """Verify API caller identity. In local debug mode, allows local requests without header."""
    if settings.debug and x_api_key is None:
        return "local-maintainer"
    if x_api_key and hmac.compare_digest(x_api_key, settings.admin_api_key):
        return "authenticated-maintainer"
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing X-API-Key header.",
    )

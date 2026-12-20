"""Authenticated proxy identity for anonymous, session-owned backend requests."""

import hashlib
import hmac
from time import time
from uuid import UUID

from dubai_planner.config import Settings
from dubai_planner.domain.errors import AccessDeniedError, ConfigurationError


def validate_backend_secrets(settings: Settings) -> None:
    for secret in (settings.backend_service_token, settings.session_signing_secret):
        if secret is None or len(secret.get_secret_value()) < 32:
            raise ConfigurationError(
                "Backend service token and session signing secret need 32 characters"
            )


def session_signature(session_id: UUID, timestamp: int, secret: str) -> str:
    payload = f"{session_id}.{timestamp}".encode()
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def verify_session(
    settings: Settings,
    token: str | None,
    session_id: str | None,
    timestamp: str | None,
    signature: str | None,
    *,
    now: float | None = None,
) -> UUID:
    if not settings.backend_service_token or not settings.session_signing_secret:
        raise AccessDeniedError("Trusted proxy identity required")
    if not token or not hmac.compare_digest(
        token, settings.backend_service_token.get_secret_value()
    ):
        raise AccessDeniedError("Trusted proxy identity required")
    try:
        sid, issued = UUID(session_id or ""), int(timestamp or "")
    except ValueError:
        raise AccessDeniedError("Trusted proxy identity required") from None
    if abs((time() if now is None else now) - issued) > 300:
        raise AccessDeniedError("Trusted proxy identity required")
    expected = session_signature(sid, issued, settings.session_signing_secret.get_secret_value())
    if not signature or not hmac.compare_digest(signature, expected):
        raise AccessDeniedError("Trusted proxy identity required")
    return sid

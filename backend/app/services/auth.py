"""Single-user auth: one password from APP_PASSWORD, signed session cookie.

This is a personal tool with one owner and one deployed URL, so a full user/account
system would be overhead; a signed cookie keeps the data private without one.
If APP_PASSWORD is unset (local dev only) auth is disabled.
"""
from __future__ import annotations

import hmac

from fastapi import Cookie, HTTPException, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from ..config import get_settings

COOKIE_NAME = "cc_session"


def _signer() -> URLSafeTimedSerializer:
    s = get_settings()
    return URLSafeTimedSerializer(s.secret_key, salt="career-copilot-auth")


def auth_enabled() -> bool:
    return bool(get_settings().app_password)


def check_password(password: str) -> bool:
    return hmac.compare_digest(password, get_settings().app_password)


def make_token() -> str:
    return _signer().dumps({"u": "me"})


def verify_token(token: str) -> bool:
    try:
        _signer().loads(token, max_age=get_settings().token_ttl_seconds)
        return True
    except (BadSignature, SignatureExpired):
        return False


def require_auth(cc_session: str | None = Cookie(default=None)) -> None:
    if not auth_enabled():
        return
    if not cc_session or not verify_token(cc_session):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

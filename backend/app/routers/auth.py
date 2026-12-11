from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from ..config import get_settings
from ..services.auth import COOKIE_NAME, auth_enabled, check_password, make_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    password: str


@router.get("/status")
def status():
    return {"auth_enabled": auth_enabled()}


@router.post("/login")
def login(body: LoginIn, response: Response):
    if not auth_enabled():
        return {"ok": True, "auth_enabled": False}
    if not check_password(body.password):
        raise HTTPException(status_code=401, detail="Incorrect password")
    s = get_settings()
    response.set_cookie(
        COOKIE_NAME, make_token(), httponly=True, samesite=s.cookie_samesite, secure=s.cookie_secure,
        max_age=s.token_ttl_seconds,
    )
    return {"ok": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}

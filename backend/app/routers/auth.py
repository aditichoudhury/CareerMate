from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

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
    response.set_cookie(
        COOKIE_NAME, make_token(), httponly=True, samesite="lax", secure=True, max_age=60 * 60 * 24 * 14,
    )
    return {"ok": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}

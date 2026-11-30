from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from ..auth import COOKIE_NAME, create_session_token, verify_password
from ..config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginIn, response: Response):
    if body.username != settings.ANA_ADMIN_USERNAME or not verify_password(
        body.password, settings.ANA_ADMIN_PASSWORD_HASH
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_session_token(body.username)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.ANA_SESSION_TTL_MINUTES * 60,
    )
    return {"ok": True, "token": token}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}

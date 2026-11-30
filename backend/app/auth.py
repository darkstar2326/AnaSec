"""
Minimal single-operator auth: one admin account, JWT session cookie.

Ana is meant to run on localhost or a VPS you alone control. This is not
multi-tenant auth — it exists purely to stop an unauthenticated visitor
from reaching your API keys, source tree, or terminal tools if the box is
ever exposed to a network.
"""
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"
COOKIE_NAME = "ana_session"


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return pwd_context.verify(plain_password, password_hash)


def create_session_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ANA_SESSION_TTL_MINUTES
    )
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, settings.ANA_SECRET_KEY, algorithm=ALGORITHM)


def decode_session_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.ANA_SECRET_KEY, algorithms=[ALGORITHM])
        return payload["sub"]
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session"
        ) from exc


def get_current_user(request: Request) -> str:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    return decode_session_token(token)


def require_user(user: str = Depends(get_current_user)) -> str:
    return user

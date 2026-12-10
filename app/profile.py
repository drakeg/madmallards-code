"""Authenticated account profile and self-service password rotation."""
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError

from app.auth import (
    PASSWORDS,
    AuthSession,
    User,
    auth_session_factory,
    current_user_id,
)

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])
ATTEMPTS = defaultdict(deque)
WINDOW_SECONDS = 300
MAX_FAILURES = 5


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


@router.get("")
def profile(user_id: Annotated[str, Depends(current_user_id)]) -> dict:
    try:
        with auth_session_factory()() as db:
            user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
            if user is None:
                raise HTTPException(401, "Account unavailable")
            return {"username": user.username, "is_admin": bool(user.is_admin)}
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Account service unavailable") from exc


@router.post("/password")
def change_password(
    payload: PasswordChange,
    user_id: Annotated[str, Depends(current_user_id)],
) -> JSONResponse:
    now = time.monotonic()
    attempts = ATTEMPTS[user_id]
    while attempts and now - attempts[0] > WINDOW_SECONDS:
        attempts.popleft()
    if len(attempts) >= MAX_FAILURES:
        raise HTTPException(429, "Too many password attempts. Try again later.")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(422, "New passwords do not match")
    if payload.new_password != payload.new_password.strip():
        raise HTTPException(422, "New password must not start or end with whitespace")
    try:
        with auth_session_factory()() as db:
            user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
            if user is None:
                raise HTTPException(401, "Account unavailable")
            if not PASSWORDS.verify(payload.current_password, user.password_hash):
                attempts.append(now)
                raise HTTPException(400, "Current password is incorrect")
            if PASSWORDS.verify(payload.new_password, user.password_hash):
                raise HTTPException(422, "New password must differ from the existing password")
            user.password_hash = PASSWORDS.hash(payload.new_password)
            # Invalidates all browser sessions, including the current one.
            db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
            db.commit()
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Unable to change password") from exc
    attempts.clear()
    response = JSONResponse({"changed": True, "reauthenticate": True})
    response.delete_cookie("mmc_session", path="/", samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return response

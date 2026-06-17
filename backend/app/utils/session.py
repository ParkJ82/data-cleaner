from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from typing import Optional

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import UserSession


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def get_current_session(
    request: Request,
    session_token: Optional[str] = Cookie(default=None, alias="session_token"),
    db: AsyncSession = Depends(get_db),
) -> UserSession:
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    token_hash = hash_token(session_token)
    result = await db.execute(select(UserSession).where(UserSession.session_token_hash == token_hash))
    user_session = result.scalar_one_or_none()
    if not user_session:
        raise HTTPException(status_code=401, detail="Invalid session")

    if user_session.expires_at and user_session.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    request.state.session_token = session_token
    return user_session

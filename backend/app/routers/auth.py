from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.services.oauth import (
    build_authorize_url,
    create_dev_user_session,
    create_user_session,
    exchange_code_for_tokens,
    generate_pkce_pair,
    pop_oauth_state,
    store_oauth_state,
)
from app.utils.session import get_current_session
from app.models import UserSession

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


@router.get("/dev-login")
async def dev_login(db: AsyncSession = Depends(get_db)):
    if not settings.dev_mock_mode:
        raise HTTPException(status_code=404, detail="Dev mock mode is disabled")

    _, session_token = await create_dev_user_session(db)
    redirect = RedirectResponse(url=f"{settings.frontend_url}/objects", status_code=302)
    redirect.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return redirect


@router.get("/login")
async def login(db: AsyncSession = Depends(get_db)):
    state = secrets.token_urlsafe(32)
    verifier, challenge = generate_pkce_pair()
    await store_oauth_state(db, state, verifier)
    url = build_authorize_url(state, challenge)
    return {"authorize_url": url}


@router.get("/callback")
async def callback(
    code: str,
    state: str,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    verifier = await pop_oauth_state(db, state)
    if not verifier:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    try:
        token_data = await exchange_code_for_tokens(code, verifier)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Token exchange failed: {exc}") from exc

    _, session_token = await create_user_session(db, token_data)

    redirect = RedirectResponse(url=f"{settings.frontend_url}/objects", status_code=302)
    redirect.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return redirect


@router.get("/me")
async def me(user_session: UserSession = Depends(get_current_session)):
    return {
        "user_id": user_session.sf_user_id,
        "org_id": user_session.sf_org_id,
        "instance_url": user_session.sf_instance_url,
        "username": user_session.sf_username,
    }


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("session_token")
    return {"ok": True}

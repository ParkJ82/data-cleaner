from __future__ import annotations

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import OAuthState, UserSession
from app.utils.encryption import decrypt_value, encrypt_value
from app.utils.session import generate_session_token, hash_token

settings = get_settings()


def generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:128]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def build_authorize_url(state: str, code_challenge: str) -> str:
    params = {
        "response_type": "code",
        "client_id": settings.sf_client_id,
        "redirect_uri": settings.sf_redirect_uri,
        "scope": "api refresh_token openid id",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{settings.sf_login_url}/services/oauth2/authorize?{urlencode(params)}"


async def store_oauth_state(db: AsyncSession, state: str, code_verifier: str) -> None:
    db.add(OAuthState(state=state, code_verifier=code_verifier))
    await db.commit()


async def pop_oauth_state(db: AsyncSession, state: str) -> str | None:
    from sqlalchemy import select

    result = await db.execute(select(OAuthState).where(OAuthState.state == state))
    row = result.scalar_one_or_none()
    if not row:
        return None
    verifier = row.code_verifier
    await db.execute(delete(OAuthState).where(OAuthState.state == state))
    await db.commit()
    return verifier


async def exchange_code_for_tokens(code: str, code_verifier: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.sf_login_url}/services/oauth2/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": settings.sf_client_id,
                "client_secret": settings.sf_client_secret,
                "redirect_uri": settings.sf_redirect_uri,
                "code_verifier": code_verifier,
            },
        )
        response.raise_for_status()
        return response.json()


async def refresh_access_token(refresh_token: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.sf_login_url}/services/oauth2/token",
            data={
                "grant_type": "refresh_token",
                "client_id": settings.sf_client_id,
                "client_secret": settings.sf_client_secret,
                "refresh_token": refresh_token,
            },
        )
        if response.status_code != 200:
            raise ValueError("Token refresh failed")
        return response.json()


async def create_dev_user_session(db: AsyncSession) -> tuple[UserSession, str]:
    from app.services.mock_data import MOCK_ORG_ID, MOCK_USER_ID

    token_data = {
        "access_token": "mock_access_token",
        "refresh_token": "mock_refresh_token",
        "id": f"https://login.salesforce.com/id/{MOCK_ORG_ID}/{MOCK_USER_ID}",
        "organization_id": MOCK_ORG_ID,
        "instance_url": "https://mock.my.salesforce.com",
    }
    session, token = await create_user_session(db, token_data)
    session.sf_username = "dev.mock@example.com"
    await db.commit()
    return session, token


async def create_user_session(db: AsyncSession, token_data: dict) -> tuple[UserSession, str]:
    session_token = generate_session_token()
    user_session = UserSession(
        session_token_hash=hash_token(session_token),
        sf_user_id=token_data["id"].split("/")[-1] if "/" in token_data.get("id", "") else token_data.get("id", ""),
        sf_org_id=token_data.get("organization_id", ""),
        sf_instance_url=token_data["instance_url"],
        access_token_enc=encrypt_value(token_data["access_token"]),
        refresh_token_enc=encrypt_value(token_data.get("refresh_token", "")),
    )
    db.add(user_session)
    await db.commit()
    await db.refresh(user_session)
    return user_session, session_token


def get_access_token(user_session: UserSession) -> str:
    return decrypt_value(user_session.access_token_enc)


def get_refresh_token(user_session: UserSession) -> str:
    return decrypt_value(user_session.refresh_token_enc)


async def ensure_valid_token(db: AsyncSession, user_session: UserSession) -> str:
    try:
        return get_access_token(user_session)
    except RuntimeError:
        raise ValueError("Session invalid")

    # Token refresh on 401 is handled by SalesforceClient


async def update_tokens(db: AsyncSession, user_session: UserSession, token_data: dict) -> str:
    user_session.access_token_enc = encrypt_value(token_data["access_token"])
    if token_data.get("refresh_token"):
        user_session.refresh_token_enc = encrypt_value(token_data["refresh_token"])
    await db.commit()
    return token_data["access_token"]

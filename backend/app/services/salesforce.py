from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UserSession
from app.services.oauth import get_access_token, get_refresh_token, refresh_access_token, update_tokens

logger = logging.getLogger(__name__)

API_VERSION = "v62.0"


class SalesforceAPIError(Exception):
    def __init__(self, message: str, status_code: int = 0, errors: list | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.errors = errors or []


class SalesforceClient:
    def __init__(self, user_session: UserSession, db: AsyncSession):
        self.user_session = user_session
        self.db = db
        self.instance_url = user_session.sf_instance_url.rstrip("/")
        self._access_token = get_access_token(user_session)

    @property
    def base_url(self) -> str:
        return f"{self.instance_url}/services/data/{API_VERSION}"

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self._access_token}"
        headers.setdefault("Content-Type", "application/json")

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.request(method, url, headers=headers, **kwargs)

            if response.status_code == 401:
                try:
                    token_data = await refresh_access_token(get_refresh_token(self.user_session))
                    self._access_token = await update_tokens(self.db, self.user_session, token_data)
                    headers["Authorization"] = f"Bearer {self._access_token}"
                    response = await client.request(method, url, headers=headers, **kwargs)
                except Exception:
                    raise SalesforceAPIError("Authentication expired. Please log in again.", 401)

            if response.status_code == 429:
                raise SalesforceAPIError(
                    "Salesforce API rate limit exceeded. Please wait and try again.", 429
                )

            if response.status_code >= 400:
                try:
                    body = response.json()
                    errors = body if isinstance(body, list) else body.get("errors", [body])
                except Exception:
                    errors = [{"message": response.text}]
                raise SalesforceAPIError(
                    f"Salesforce API error: {response.status_code}",
                    response.status_code,
                    errors if isinstance(errors, list) else [errors],
                )

            if response.status_code == 204 or not response.content:
                return None
            return response.json()

    async def get_global_describe(self) -> dict:
        return await self._request("GET", "/sobjects/")

    async def describe_object(self, object_name: str) -> dict:
        return await self._request("GET", f"/sobjects/{object_name}/describe")

    async def get_record_types(self, object_name: str) -> list[dict]:
        describe = await self.describe_object(object_name)
        record_types = describe.get("recordTypeInfos", [])
        return [rt for rt in record_types if rt.get("available") and not rt.get("master")]

    async def insert_record(self, object_name: str, data: dict) -> dict:
        return await self._request("POST", f"/sobjects/{object_name}/", json=data)

    async def find_duplicates(self, object_name: str, records: list[dict]) -> dict:
        return await self._request(
            "POST",
            f"/sobjects/{object_name}/duplicate",
            json={"records": records},
        )

    async def query(self, soql: str) -> dict:
        import urllib.parse

        encoded = urllib.parse.quote(soql, safe="")
        return await self._request("GET", f"/query?q={encoded}")

    async def sample_records(self, object_name: str, fields: list[str], limit: int = 100) -> list[dict]:
        field_list = ", ".join(fields[:20])
        soql = f"SELECT {field_list} FROM {object_name} LIMIT {limit}"
        result = await self.query(soql)
        return result.get("records", [])

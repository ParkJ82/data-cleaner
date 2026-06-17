from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import UserSession
from app.services.metadata import filter_createable_objects, filter_createable_fields, get_cached_describe
from app.services.mock_data import MOCK_OBJECTS, MOCK_RECORD_TYPES, get_mock_schema
from app.services.salesforce import SalesforceClient
from app.utils.session import get_current_session

router = APIRouter(prefix="/objects", tags=["objects"])
settings = get_settings()


@router.get("")
async def list_objects(
    search: str = Query(default=""),
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    if settings.dev_mock_mode:
        objects = list(MOCK_OBJECTS)
    else:
        client = SalesforceClient(user_session, db)
        global_describe = await client.get_global_describe()
        objects = filter_createable_objects(global_describe)

    if search:
        q = search.lower()
        objects = [
            o
            for o in objects
            if q in o["name"].lower() or q in o["label"].lower()
        ]

    return {"objects": objects, "total": len(objects)}


@router.get("/{object_name}/record-types")
async def list_record_types(
    object_name: str,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    if settings.dev_mock_mode:
        return {"recordTypes": MOCK_RECORD_TYPES.get(object_name, [])}

    client = SalesforceClient(user_session, db)
    record_types = await client.get_record_types(object_name)
    return {"recordTypes": record_types}


@router.get("/{object_name}/describe")
async def describe_object(
    object_name: str,
    record_type_id: Optional[str] = Query(default=None),
    refresh: bool = Query(default=False),
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    if settings.dev_mock_mode:
        payload = get_mock_schema(object_name, record_type_id)
    else:
        client = SalesforceClient(user_session, db)
        payload = await get_cached_describe(
            db, user_session.sf_org_id, object_name, record_type_id, client, force_refresh=refresh
        )
    return {
        "objectName": payload["objectName"],
        "label": payload["label"],
        "recordTypeId": payload.get("recordTypeId"),
        "fields": payload["fields"],
    }


@router.post("/{object_name}/refresh-schema")
async def refresh_schema(
    object_name: str,
    record_type_id: Optional[str] = Query(default=None),
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    if settings.dev_mock_mode:
        payload = get_mock_schema(object_name, record_type_id)
    else:
        client = SalesforceClient(user_session, db)
        payload = await get_cached_describe(
            db, user_session.sf_org_id, object_name, record_type_id, client, force_refresh=True
        )
    return {"refreshed": True, "fieldCount": len(payload["fields"])}

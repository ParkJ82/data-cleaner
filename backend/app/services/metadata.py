from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import MetadataCache
from app.services.salesforce import SalesforceClient

logger = logging.getLogger(__name__)
settings = get_settings()


def filter_createable_objects(global_describe: dict) -> list[dict]:
    sobjects = global_describe.get("sobjects", [])
    return sorted(
        [
            {
                "name": obj["name"],
                "label": obj["label"],
                "labelPlural": obj.get("labelPlural", obj["label"]),
                "keyPrefix": obj.get("keyPrefix"),
                "custom": obj.get("custom", False),
            }
            for obj in sobjects
            if obj.get("createable") and obj.get("queryable")
        ],
        key=lambda x: x["label"].lower(),
    )


def filter_createable_fields(describe: dict, record_type_id: str | None = None) -> list[dict]:
    fields = []
    record_type_map: dict[str, dict] = {}

    for rt in describe.get("recordTypeInfos", []):
        record_type_map[rt["recordTypeId"]] = rt

    for field in describe.get("fields", []):
        if not field.get("createable"):
            continue
        if field.get("type") in ("address",):
            continue
        if field.get("calculated") or field.get("autoNumber"):
            continue

        picklist_values = []
        if field.get("type") == "picklist" or field.get("type") == "multipicklist":
            for pv in field.get("picklistValues", []):
                if pv.get("active"):
                    picklist_values.append({"value": pv["value"], "label": pv["label"]})

        field_info = {
            "name": field["name"],
            "label": field["label"],
            "type": field["type"],
            "nillable": field.get("nillable", True),
            "required": not field.get("nillable", True) and field.get("createable"),
            "length": field.get("length"),
            "precision": field.get("precision"),
            "scale": field.get("scale"),
            "picklistValues": picklist_values,
            "referenceTo": field.get("referenceTo", []),
            "defaultValue": field.get("defaultValue"),
            "htmlFormatted": field.get("htmlFormatted", False),
        }
        fields.append(field_info)

    return fields


def build_json_schema_for_extraction(fields: list[dict]) -> dict:
    properties: dict[str, Any] = {}
    required: list[str] = []

    type_map = {
        "string": "string",
        "textarea": "string",
        "email": "string",
        "phone": "string",
        "url": "string",
        "picklist": "string",
        "multipicklist": "string",
        "boolean": "boolean",
        "int": "integer",
        "double": "number",
        "currency": "number",
        "percent": "number",
        "date": "string",
        "datetime": "string",
        "time": "string",
        "reference": "string",
        "id": "string",
    }

    for field in fields:
        sf_type = field["type"]
        json_type = type_map.get(sf_type, "string")
        prop: dict[str, Any] = {"type": json_type, "description": field["label"]}

        if field.get("picklistValues"):
            prop["enum"] = [pv["value"] for pv in field["picklistValues"]]

        properties[field["name"]] = prop
        if field.get("required"):
            required.append(field["name"])

    schema = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


async def get_cached_describe(
    db: AsyncSession,
    org_id: str,
    object_name: str,
    record_type_id: str | None,
    client: SalesforceClient,
    force_refresh: bool = False,
) -> dict:
    if not force_refresh:
        query = select(MetadataCache).where(
            MetadataCache.org_id == org_id,
            MetadataCache.object_name == object_name,
            MetadataCache.record_type_id == record_type_id,
        )
        result = await db.execute(query)
        cached = result.scalar_one_or_none()
        if cached:
            age = (datetime.now(timezone.utc) - cached.cached_at.replace(tzinfo=timezone.utc)).total_seconds()
            if age < settings.metadata_cache_ttl_seconds:
                return json.loads(cached.describe_json)

    describe = await client.describe_object(object_name)
    fields = filter_createable_fields(describe, record_type_id)

    payload = {
        "objectName": object_name,
        "label": describe.get("label"),
        "recordTypeId": record_type_id,
        "fields": fields,
        "rawDescribe": describe,
    }

    query = select(MetadataCache).where(
        MetadataCache.org_id == org_id,
        MetadataCache.object_name == object_name,
        MetadataCache.record_type_id == record_type_id,
    )
    result = await db.execute(query)
    existing = result.scalar_one_or_none()

    if existing:
        existing.describe_json = json.dumps(payload)
        existing.cached_at = datetime.now(timezone.utc)
    else:
        db.add(
            MetadataCache(
                org_id=org_id,
                object_name=object_name,
                record_type_id=record_type_id,
                describe_json=json.dumps(payload),
            )
        )
    await db.commit()
    return payload

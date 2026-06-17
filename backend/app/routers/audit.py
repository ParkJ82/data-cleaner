from __future__ import annotations

import json

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import ExtractionAttempt, UserSession
from app.services.ollama import check_ollama_health
from app.utils.session import get_current_session

router = APIRouter(tags=["audit", "settings"])
settings = get_settings()


@router.get("/audit")
async def list_audit(
    search: str = Query(default=""),
    object_name: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    query = select(ExtractionAttempt).where(ExtractionAttempt.session_id == user_session.id)

    if object_name:
        query = query.where(ExtractionAttempt.object_name == object_name)
    if status:
        query = query.where(ExtractionAttempt.status == status)

    query = query.order_by(ExtractionAttempt.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(query)
    attempts = result.scalars().all()

    items = []
    for a in attempts:
        if search:
            haystack = f"{a.object_name} {a.source_type} {a.status} {a.resulting_record_id or ''}".lower()
            if search.lower() not in haystack:
                continue
        items.append({
            "id": a.id,
            "objectName": a.object_name,
            "recordTypeId": a.record_type_id,
            "sourceType": a.source_type,
            "status": a.status,
            "resultingRecordId": a.resulting_record_id,
            "approvalTimestamp": a.approval_timestamp.isoformat() if a.approval_timestamp else None,
            "createdAt": a.created_at.isoformat() if a.created_at else None,
            "insertResult": json.loads(a.insert_result) if a.insert_result else None,
        })

    return {"items": items, "total": len(items)}


@router.get("/audit/{attempt_id}")
async def get_audit_detail(
    attempt_id: str,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ExtractionAttempt).where(
            ExtractionAttempt.id == attempt_id,
            ExtractionAttempt.session_id == user_session.id,
        )
    )
    attempt = result.scalar_one_or_none()
    if not attempt:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Not found")

    return {
        "id": attempt.id,
        "sfUserId": attempt.sf_user_id,
        "sfOrgId": attempt.sf_org_id,
        "objectName": attempt.object_name,
        "recordTypeId": attempt.record_type_id,
        "sourceType": attempt.source_type,
        "fileIds": json.loads(attempt.file_ids) if attempt.file_ids else [],
        "rawAiOutput": attempt.raw_ai_output,
        "candidateValues": json.loads(attempt.candidate_values or "{}"),
        "userEditsDiff": json.loads(attempt.user_edits_diff or "{}"),
        "validationResults": json.loads(attempt.validation_results or "{}"),
        "duplicateWarnings": json.loads(attempt.duplicate_warnings or "[]"),
        "anomalyWarnings": json.loads(attempt.anomaly_warnings or "[]"),
        "confidenceSignals": json.loads(attempt.confidence_signals or "{}"),
        "status": attempt.status,
        "approvalTimestamp": attempt.approval_timestamp.isoformat() if attempt.approval_timestamp else None,
        "resultingRecordId": attempt.resulting_record_id,
        "insertResult": json.loads(attempt.insert_result) if attempt.insert_result else None,
        "createdAt": attempt.created_at.isoformat() if attempt.created_at else None,
    }


@router.get("/settings")
async def get_settings_endpoint(user_session: UserSession = Depends(get_current_session)):
    ollama = await check_ollama_health()
    return {
        "ollama": {
            "baseUrl": settings.ollama_base_url,
            "textModel": settings.ollama_text_model,
            "visionModel": settings.ollama_vision_model,
            **ollama,
        },
        "fileRetentionHours": settings.file_retention_hours,
        "metadataCacheTtlSeconds": settings.metadata_cache_ttl_seconds,
    }

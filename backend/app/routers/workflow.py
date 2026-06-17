from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import ExtractionAttempt, UploadedFile, UserSession
from app.services.audit import get_or_compute_field_stats, update_attempt
from app.services.confidence import compute_confidence_signals
from app.services.duplicates import check_anomalies, check_duplicates
from app.services.input_processor import load_file_content, preprocess_input, store_file
from app.services.metadata import get_cached_describe
from app.services.mock_data import (
    MOCK_ANOMALY_STATS,
    MOCK_DUPLICATES,
    get_mock_schema,
    mock_extract_candidates,
    mock_insert_record_id,
)
from app.services.ollama import OllamaError, extract_fields
from app.services.salesforce import SalesforceAPIError, SalesforceClient
from app.services.validation import has_blocking_errors, map_salesforce_errors, validate_all_fields
from app.utils.session import get_current_session

router = APIRouter(prefix="/workflow", tags=["workflow"])
settings = get_settings()


class TextInput(BaseModel):
    text: str
    object_name: str
    record_type_id: Optional[str] = None


class ApproveRequest(BaseModel):
    attempt_id: str
    values: dict


@router.post("/upload")
async def upload_file(
    object_name: str = Form(...),
    record_type_id: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    file_meta = await store_file(
        user_session.id, file.filename or "upload", content, file.content_type or "application/octet-stream"
    )

    uploaded = UploadedFile(
        id=file_meta["id"],
        session_id=user_session.id,
        filename=file_meta["filename"],
        content_type=file_meta["content_type"],
        storage_path=file_meta["storage_path"],
        source_type=file_meta["source_type"],
        expires_at=file_meta["expires_at"],
    )
    db.add(uploaded)
    await db.commit()

    return await _run_extraction(
        db=db,
        user_session=user_session,
        object_name=object_name,
        record_type_id=record_type_id,
        source_type=file_meta["source_type"],
        content=content,
        file_ids=[file_meta["id"]],
        filename=file_meta["filename"],
        storage_path=file_meta["storage_path"],
    )


@router.post("/paste")
async def paste_text(
    body: TextInput,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    content = body.text.encode("utf-8")
    return await _run_extraction(
        db=db,
        user_session=user_session,
        object_name=body.object_name,
        record_type_id=body.record_type_id,
        source_type="text",
        content=content,
        file_ids=[],
    )


async def _get_schema(
    db: AsyncSession,
    user_session: UserSession,
    object_name: str,
    record_type_id: Optional[str],
    force_refresh: bool = False,
) -> dict:
    if settings.dev_mock_mode:
        return get_mock_schema(object_name, record_type_id)
    client = SalesforceClient(user_session, db)
    return await get_cached_describe(
        db, user_session.sf_org_id, object_name, record_type_id, client, force_refresh=force_refresh
    )


async def _run_extraction(
    db: AsyncSession,
    user_session: UserSession,
    object_name: str,
    record_type_id: Optional[str],
    source_type: str,
    content: bytes,
    file_ids: list[str],
    filename: str = "",
    storage_path: Optional[str] = None,
) -> dict:
    schema = await _get_schema(db, user_session, object_name, record_type_id)
    fields = schema["fields"]
    if not fields:
        raise HTTPException(status_code=400, detail="No createable fields found for this object")

    if storage_path:
        content = load_file_content(storage_path)

    processed = preprocess_input(source_type, content, filename)
    source_text = processed["text"]

    if settings.dev_mock_mode:
        extraction = mock_extract_candidates(object_name, source_text or "Mock source content")
        duplicates = MOCK_DUPLICATES if object_name in ("Contact", "Account") else []
        anomalies = check_anomalies(fields, extraction["candidates"], MOCK_ANOMALY_STATS)
    else:
        client = SalesforceClient(user_session, db)
        try:
            extraction = await extract_fields(
                source_text=source_text or "See attached image",
                fields=fields,
                object_label=schema.get("label", object_name),
                images=processed.get("images") if processed.get("needs_vision") else None,
            )
        except OllamaError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        field_stats = await get_or_compute_field_stats(
            db, client, user_session.sf_org_id, object_name, fields
        )
        anomalies = check_anomalies(fields, extraction["candidates"], field_stats)
        duplicates = await check_duplicates(client, object_name, extraction["candidates"])

    candidates = extraction["candidates"]
    validation = validate_all_fields(fields, candidates)
    confidence = compute_confidence_signals(fields, candidates, source_text, validation)

    attempt = ExtractionAttempt(
        id=str(uuid.uuid4()),
        session_id=user_session.id,
        sf_user_id=user_session.sf_user_id,
        sf_org_id=user_session.sf_org_id,
        object_name=object_name,
        record_type_id=record_type_id,
        source_type=source_type,
        file_ids=json.dumps(file_ids) if file_ids else None,
        raw_ai_output=extraction.get("raw_output", ""),
        candidate_values=json.dumps(candidates),
        validation_results=json.dumps(validation),
        duplicate_warnings=json.dumps(duplicates),
        anomaly_warnings=json.dumps(anomalies),
        confidence_signals=json.dumps(confidence),
        status="pending_review",
    )
    db.add(attempt)
    await db.commit()

    return {
        "attemptId": attempt.id,
        "objectName": object_name,
        "recordTypeId": record_type_id,
        "fields": fields,
        "candidates": candidates,
        "validation": validation,
        "confidence": confidence,
        "duplicates": duplicates,
        "anomalies": anomalies,
        "preview": {
            "type": processed["preview_type"],
            "content": processed["preview_content"],
        },
        "canApprove": not has_blocking_errors(validation),
    }


@router.get("/attempts/{attempt_id}")
async def get_attempt(
    attempt_id: str,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    result = await db.execute(
        select(ExtractionAttempt).where(
            ExtractionAttempt.id == attempt_id,
            ExtractionAttempt.session_id == user_session.id,
        )
    )
    attempt = result.scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    schema = await _get_schema(db, user_session, attempt.object_name, attempt.record_type_id)

    candidates = json.loads(attempt.candidate_values or "{}")
    validation = json.loads(attempt.validation_results or "{}")
    return {
        "attemptId": attempt.id,
        "objectName": attempt.object_name,
        "recordTypeId": attempt.record_type_id,
        "fields": schema["fields"],
        "candidates": candidates,
        "validation": validation,
        "confidence": json.loads(attempt.confidence_signals or "{}"),
        "duplicates": json.loads(attempt.duplicate_warnings or "[]"),
        "anomalies": json.loads(attempt.anomaly_warnings or "[]"),
        "status": attempt.status,
        "canApprove": not has_blocking_errors(validation),
        "resultingRecordId": attempt.resulting_record_id,
        "insertResult": json.loads(attempt.insert_result) if attempt.insert_result else None,
    }


@router.post("/attempts/{attempt_id}/validate")
async def revalidate(
    attempt_id: str,
    body: ApproveRequest,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    result = await db.execute(
        select(ExtractionAttempt).where(
            ExtractionAttempt.id == attempt_id,
            ExtractionAttempt.session_id == user_session.id,
        )
    )
    attempt = result.scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    schema = await _get_schema(db, user_session, attempt.object_name, attempt.record_type_id)
    fields = schema["fields"]
    original = json.loads(attempt.candidate_values or "{}")
    edits = {k: v for k, v in body.values.items() if original.get(k) != v}

    validation = validate_all_fields(fields, body.values)
    confidence = compute_confidence_signals(fields, body.values, attempt.raw_ai_output or "", validation)

    if settings.dev_mock_mode:
        anomalies = check_anomalies(fields, body.values, MOCK_ANOMALY_STATS)
        duplicates = MOCK_DUPLICATES if attempt.object_name in ("Contact", "Account") else []
    else:
        client = SalesforceClient(user_session, db)
        field_stats = await get_or_compute_field_stats(
            db, client, user_session.sf_org_id, attempt.object_name, fields
        )
        anomalies = check_anomalies(fields, body.values, field_stats)
        duplicates = await check_duplicates(client, attempt.object_name, body.values)

    await update_attempt(
        db,
        attempt,
        user_edits_diff=edits,
        validation_results=validation,
        confidence_signals=confidence,
        anomaly_warnings=anomalies,
        duplicate_warnings=duplicates,
    )

    return {
        "validation": validation,
        "confidence": confidence,
        "anomalies": anomalies,
        "duplicates": duplicates,
        "canApprove": not has_blocking_errors(validation),
    }


@router.post("/attempts/{attempt_id}/approve")
async def approve_and_insert(
    attempt_id: str,
    body: ApproveRequest,
    user_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    result = await db.execute(
        select(ExtractionAttempt).where(
            ExtractionAttempt.id == attempt_id,
            ExtractionAttempt.session_id == user_session.id,
        )
    )
    attempt = result.scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")

    if attempt.status == "inserted":
        raise HTTPException(status_code=400, detail="Record already inserted")

    schema = await _get_schema(db, user_session, attempt.object_name, attempt.record_type_id)
    fields = schema["fields"]
    validation = validate_all_fields(fields, body.values)

    if has_blocking_errors(validation):
        raise HTTPException(status_code=400, detail="Cannot approve with validation errors")

    if settings.dev_mock_mode:
        record_id = mock_insert_record_id(attempt.object_name)
        await update_attempt(
            db,
            attempt,
            status="inserted",
            approval_timestamp=datetime.now(timezone.utc),
            resulting_record_id=record_id,
            insert_result={"success": True, "id": record_id, "mock": True},
            candidate_values=body.values,
            validation_results=validation,
        )
        return {"success": True, "recordId": record_id, "mock": True}

    client = SalesforceClient(user_session, db)
    insert_data = {k: v for k, v in body.values.items() if v is not None and v != ""}
    if attempt.record_type_id:
        insert_data["RecordTypeId"] = attempt.record_type_id

    try:
        result_data = await client.insert_record(attempt.object_name, insert_data)
        record_id = result_data.get("id") if result_data else None
        await update_attempt(
            db,
            attempt,
            status="inserted",
            approval_timestamp=datetime.now(timezone.utc),
            resulting_record_id=record_id,
            insert_result={"success": True, "id": record_id},
            candidate_values=body.values,
            validation_results=validation,
        )
        return {"success": True, "recordId": record_id}
    except SalesforceAPIError as exc:
        field_errors = map_salesforce_errors(exc.errors)
        await update_attempt(
            db,
            attempt,
            insert_result={"success": False, "errors": exc.errors, "fieldErrors": field_errors},
            validation_results={**validation, **{k: [v] for k, v in field_errors.items() if k != "_general"}},
        )
        raise HTTPException(
            status_code=422,
            detail={"message": str(exc), "fieldErrors": field_errors, "errors": exc.errors},
        ) from exc

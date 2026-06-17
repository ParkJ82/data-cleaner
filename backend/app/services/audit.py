from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ExtractionAttempt, FieldStatistics
from app.services.duplicates import check_anomalies, check_duplicates, compute_field_statistics
from app.services.salesforce import SalesforceClient

logger = logging.getLogger(__name__)


async def get_or_compute_field_stats(
    db: AsyncSession,
    client: SalesforceClient,
    org_id: str,
    object_name: str,
    fields: list[dict],
) -> dict[str, dict]:
    stored: dict[str, dict] = {}
    result = await db.execute(
        select(FieldStatistics).where(
            FieldStatistics.org_id == org_id,
            FieldStatistics.object_name == object_name,
        )
    )
    rows = result.scalars().all()
    for row in rows:
        stored[row.field_name] = json.loads(row.stats_json)

    missing_fields = [f for f in fields if f["name"] not in stored][:10]
    if missing_fields:
        try:
            field_names = [f["name"] for f in missing_fields]
            records = await client.sample_records(object_name, field_names)
            for field in missing_fields:
                stats = compute_field_statistics(records, field["name"])
                stored[field["name"]] = stats
                db.add(
                    FieldStatistics(
                        org_id=org_id,
                        object_name=object_name,
                        field_name=field["name"],
                        stats_json=json.dumps(stats),
                        sample_size=stats.get("sample_size", 0),
                    )
                )
            await db.commit()
        except Exception as exc:
            logger.warning("Could not sample records for anomaly detection: %s", exc)

    return stored


async def update_attempt(
    db: AsyncSession,
    attempt: ExtractionAttempt,
    **kwargs: Any,
) -> ExtractionAttempt:
    for key, value in kwargs.items():
        if key in (
            "raw_ai_output",
            "candidate_values",
            "user_edits_diff",
            "validation_results",
            "duplicate_warnings",
            "anomaly_warnings",
            "confidence_signals",
            "status",
            "resulting_record_id",
            "insert_result",
        ):
            if isinstance(value, (dict, list)):
                setattr(attempt, key, json.dumps(value))
            else:
                setattr(attempt, key, value)
        else:
            setattr(attempt, key, value)
    attempt.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(attempt)
    return attempt

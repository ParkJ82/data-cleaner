from __future__ import annotations

import json
import logging
from typing import Any

import numpy as np

from app.services.salesforce import SalesforceClient

logger = logging.getLogger(__name__)


async def check_duplicates(
    client: SalesforceClient,
    object_name: str,
    values: dict[str, Any],
) -> list[dict]:
    warnings: list[dict] = []
    try:
        record = {k: v for k, v in values.items() if v is not None and v != ""}
        result = await client.find_duplicates(object_name, [record])
        duplicate_results = result.get("duplicateResults", []) if result else []
        for dup in duplicate_results:
            match_records = dup.get("matchResults", [])
            for match in match_records:
                for mr in match.get("matchRecords", []):
                    rec = mr.get("record", {})
                    warnings.append({
                        "recordId": rec.get("Id"),
                        "matchConfidence": mr.get("matchConfidence"),
                        "fields": {k: v for k, v in rec.items() if not k.endswith("__r")},
                    })
    except Exception as exc:
        logger.warning("Duplicate check failed (may not be enabled): %s", exc)
    return warnings


def compute_field_statistics(records: list[dict], field_name: str) -> dict:
    values = [r.get(field_name) for r in records if r.get(field_name) is not None]
    if not values:
        return {"sample_size": 0}

    str_values = [str(v) for v in values]
    lengths = [len(s) for s in str_values]
    null_rate = 1 - (len(values) / max(len(records), 1))

    stats: dict[str, Any] = {
        "sample_size": len(records),
        "null_rate": null_rate,
        "length_mean": float(np.mean(lengths)) if lengths else 0,
        "length_std": float(np.std(lengths)) if len(lengths) > 1 else 0,
        "value_frequencies": {},
    }

    for v in str_values:
        stats["value_frequencies"][v] = stats["value_frequencies"].get(v, 0) + 1

    return stats


def check_anomalies(
    fields: list[dict],
    values: dict[str, Any],
    stored_stats: dict[str, dict],
) -> list[dict]:
    warnings: list[dict] = []
    for field in fields:
        name = field["name"]
        val = values.get(name)
        if val is None or val == "":
            continue
        stats = stored_stats.get(name)
        if not stats or stats.get("sample_size", 0) < 10:
            continue

        str_val = str(val)
        length = len(str_val)
        mean = stats.get("length_mean", 0)
        std = stats.get("length_std", 0)
        if std > 0:
            z_score = abs(length - mean) / std
            if z_score > 2.5:
                warnings.append({
                    "field": name,
                    "type": "length_anomaly",
                    "message": f"Value length ({length}) is unusual compared to existing records",
                })

        if field.get("type") == "picklist" and field.get("picklistValues"):
            freqs = stats.get("value_frequencies", {})
            if freqs and str_val not in freqs:
                warnings.append({
                    "field": name,
                    "type": "novel_picklist",
                    "message": f"Picklist value '{str_val}' is rare or new in existing data",
                })

    return warnings

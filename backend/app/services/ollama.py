from __future__ import annotations

import base64
import json
import logging
from typing import Any

import httpx

from app.config import get_settings
from app.services.metadata import build_json_schema_for_extraction

logger = logging.getLogger(__name__)
settings = get_settings()


class OllamaError(Exception):
    pass


async def check_ollama_health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.ollama_base_url}/api/tags")
            response.raise_for_status()
            models = [m["name"] for m in response.json().get("models", [])]
            return {
                "reachable": True,
                "models": models,
                "text_model_available": any(settings.ollama_text_model in m for m in models),
                "vision_model_available": any(settings.ollama_vision_model in m for m in models),
            }
    except Exception as exc:
        logger.warning("Ollama unreachable: %s", exc)
        return {"reachable": False, "models": [], "error": str(exc)}


def _build_extraction_prompt(source_text: str, fields: list[dict], object_label: str) -> str:
    field_descriptions = []
    for f in fields:
        desc = f"- {f['name']} ({f['label']}): type={f['type']}"
        if f.get("required"):
            desc += ", REQUIRED"
        if f.get("picklistValues"):
            values = ", ".join(pv["value"] for pv in f["picklistValues"][:20])
            desc += f", picklist=[{values}]"
        field_descriptions.append(desc)

    return f"""Extract field values for a Salesforce {object_label} record from the source content below.
Return ONLY the JSON object with field API names as keys. Use null for fields you cannot determine.
Do not invent values. Only extract what is explicitly stated or clearly implied in the source.

Fields:
{chr(10).join(field_descriptions)}

Source content:
{source_text[:12000]}
"""


async def extract_fields(
    source_text: str,
    fields: list[dict],
    object_label: str,
    images: list[bytes] | None = None,
) -> dict[str, Any]:
    schema = build_json_schema_for_extraction(fields)
    use_vision = bool(images)
    model = settings.ollama_vision_model if use_vision else settings.ollama_text_model

    prompt = _build_extraction_prompt(source_text, fields, object_label)

    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": schema,
        "options": {"temperature": 0.1},
    }

    if use_vision and images:
        payload["images"] = [base64.b64encode(img).decode() for img in images[:3]]

    async with httpx.AsyncClient(timeout=300.0) as client:
        response = await client.post(f"{settings.ollama_base_url}/api/generate", json=payload)
        if response.status_code != 200:
            raise OllamaError(f"Ollama request failed: {response.status_code} - {response.text}")

        result = response.json()
        raw = result.get("response", "")

    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        # Attempt repair: find JSON object in response
        import re

        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
        else:
            raise OllamaError("Failed to parse structured output from model")

    if not isinstance(parsed, dict):
        raise OllamaError("Model output is not a JSON object")

    return {"raw_output": raw, "candidates": parsed}

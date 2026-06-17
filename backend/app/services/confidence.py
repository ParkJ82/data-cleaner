from __future__ import annotations

import re
from typing import Any


def _normalize_for_match(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def _value_in_source(value: Any, source_text: str) -> bool:
    if value is None or value == "":
        return False
    str_val = str(value)
    norm_source = _normalize_for_match(source_text)
    norm_val = _normalize_for_match(str_val)
    if norm_val in norm_source:
        return True
    # Partial match for longer values
    if len(norm_val) > 5:
        words = norm_val.split()
        if len(words) > 1 and all(w in norm_source for w in words if len(w) > 2):
            return True
    return False


def compute_confidence_signals(
    fields: list[dict],
    values: dict[str, Any],
    source_text: str,
    validation_results: dict[str, list[str]],
) -> dict[str, dict]:
    signals: dict[str, dict] = {}
    for field in fields:
        name = field["name"]
        val = values.get(name)
        passed_validation = name not in validation_results
        in_source = _value_in_source(val, source_text)
        needs_attention = not passed_validation or (val is not None and val != "" and not in_source)

        signals[name] = {
            "passed_validation": passed_validation,
            "found_in_source": in_source,
            "needs_attention": needs_attention,
        }
    return signals

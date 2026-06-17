from __future__ import annotations

import re
from typing import Any

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
PHONE_RE = re.compile(r"^[\d\s\-\+\(\)\.]{7,20}$")
URL_RE = re.compile(r"^https?://[^\s]+$")


def validate_field_value(field: dict, value: Any) -> list[str]:
    errors: list[str] = []
    if value is None or value == "":
        if field.get("required"):
            errors.append("This field is required")
        return errors

    sf_type = field["type"]
    str_val = str(value)

    if sf_type in ("string", "textarea", "email", "phone", "url", "picklist"):
        if field.get("length") and len(str_val) > field["length"]:
            errors.append(f"Exceeds maximum length of {field['length']}")

    if sf_type == "email" and not EMAIL_RE.match(str_val):
        errors.append("Invalid email format")

    if sf_type == "phone" and not PHONE_RE.match(str_val):
        errors.append("Invalid phone format")

    if sf_type == "url" and not URL_RE.match(str_val):
        errors.append("Invalid URL format")

    if sf_type == "picklist" and field.get("picklistValues"):
        allowed = {pv["value"] for pv in field["picklistValues"]}
        if str_val not in allowed:
            errors.append(f"Value must be one of: {', '.join(sorted(allowed)[:10])}")

    if sf_type == "boolean":
        if not isinstance(value, bool) and str_val.lower() not in ("true", "false"):
            errors.append("Must be true or false")

    if sf_type in ("int",):
        try:
            int(str_val)
        except ValueError:
            errors.append("Must be an integer")

    if sf_type in ("double", "currency", "percent"):
        try:
            float(str_val)
        except ValueError:
            errors.append("Must be a number")

    if sf_type == "date":
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str_val):
            errors.append("Date must be YYYY-MM-DD")

    if sf_type == "datetime":
        if not re.match(r"^\d{4}-\d{2}-\d{2}T", str_val):
            errors.append("Datetime must be ISO 8601 format")

    return errors


def validate_all_fields(fields: list[dict], values: dict[str, Any]) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for field in fields:
        val = values.get(field["name"])
        field_errors = validate_field_value(field, val)
        if field_errors:
            results[field["name"]] = field_errors
    return results


def has_blocking_errors(validation_results: dict[str, list[str]]) -> bool:
    return any(len(errs) > 0 for errs in validation_results.values())


def map_salesforce_errors(errors: list) -> dict[str, str]:
    field_errors: dict[str, str] = {}
    for err in errors:
        if isinstance(err, dict):
            fields = err.get("fields", [])
            message = err.get("message", str(err))
            if fields:
                for f in fields:
                    field_errors[f] = message
            else:
                field_errors["_general"] = message
        else:
            field_errors["_general"] = str(err)
    return field_errors

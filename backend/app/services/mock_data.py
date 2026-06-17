from __future__ import annotations

import json
import re
from typing import Any, Optional

MOCK_ORG_ID = "00DMOCKORG000001"
MOCK_USER_ID = "005MOCKUSER0001"

MOCK_OBJECTS = [
    {"name": "Account", "label": "Account", "labelPlural": "Accounts", "custom": False},
    {"name": "Contact", "label": "Contact", "labelPlural": "Contacts", "custom": False},
    {"name": "Lead", "label": "Lead", "labelPlural": "Leads", "custom": False},
    {"name": "Opportunity", "label": "Opportunity", "labelPlural": "Opportunities", "custom": False},
]

MOCK_RECORD_TYPES = {
    "Account": [
        {"recordTypeId": "012MOCK000000001", "name": "Business Account", "developerName": "Business"},
        {"recordTypeId": "012MOCK000000002", "name": "Person Account", "developerName": "Person"},
    ],
    "Lead": [
        {"recordTypeId": "012MOCK000000003", "name": "Standard Lead", "developerName": "Standard"},
    ],
}

MOCK_FIELDS: dict[str, list[dict]] = {
    "Account": [
        {"name": "Name", "label": "Account Name", "type": "string", "nillable": False, "required": True, "length": 255},
        {"name": "Phone", "label": "Phone", "type": "phone", "nillable": True, "required": False, "length": 40},
        {"name": "Website", "label": "Website", "type": "url", "nillable": True, "required": False, "length": 255},
        {"name": "Industry", "label": "Industry", "type": "picklist", "nillable": True, "required": False,
         "picklistValues": [
             {"value": "Technology", "label": "Technology"},
             {"value": "Finance", "label": "Finance"},
             {"value": "Healthcare", "label": "Healthcare"},
         ]},
        {"name": "Description", "label": "Description", "type": "textarea", "nillable": True, "required": False, "length": 32000},
    ],
    "Contact": [
        {"name": "FirstName", "label": "First Name", "type": "string", "nillable": True, "required": False, "length": 40},
        {"name": "LastName", "label": "Last Name", "type": "string", "nillable": False, "required": True, "length": 80},
        {"name": "Email", "label": "Email", "type": "email", "nillable": True, "required": False, "length": 80},
        {"name": "Phone", "label": "Phone", "type": "phone", "nillable": True, "required": False, "length": 40},
        {"name": "Title", "label": "Title", "type": "string", "nillable": True, "required": False, "length": 128},
        {"name": "LeadSource", "label": "Lead Source", "type": "picklist", "nillable": True, "required": False,
         "picklistValues": [
             {"value": "Web", "label": "Web"},
             {"value": "Phone Inquiry", "label": "Phone Inquiry"},
             {"value": "Partner Referral", "label": "Partner Referral"},
         ]},
    ],
    "Lead": [
        {"name": "Company", "label": "Company", "type": "string", "nillable": False, "required": True, "length": 255},
        {"name": "FirstName", "label": "First Name", "type": "string", "nillable": True, "required": False, "length": 40},
        {"name": "LastName", "label": "Last Name", "type": "string", "nillable": False, "required": True, "length": 80},
        {"name": "Email", "label": "Email", "type": "email", "nillable": True, "required": False, "length": 80},
        {"name": "Status", "label": "Status", "type": "picklist", "nillable": True, "required": False,
         "picklistValues": [
             {"value": "Open - Not Contacted", "label": "Open - Not Contacted"},
             {"value": "Working - Contacted", "label": "Working - Contacted"},
         ]},
    ],
    "Opportunity": [
        {"name": "Name", "label": "Opportunity Name", "type": "string", "nillable": False, "required": True, "length": 120},
        {"name": "StageName", "label": "Stage", "type": "picklist", "nillable": False, "required": True,
         "picklistValues": [
             {"value": "Prospecting", "label": "Prospecting"},
             {"value": "Qualification", "label": "Qualification"},
             {"value": "Closed Won", "label": "Closed Won"},
         ]},
        {"name": "Amount", "label": "Amount", "type": "currency", "nillable": True, "required": False},
        {"name": "CloseDate", "label": "Close Date", "type": "date", "nillable": False, "required": True},
    ],
}

MOCK_DUPLICATES = [
    {
        "recordId": "003MOCKDUP000001",
        "matchConfidence": 87,
        "fields": {"Id": "003MOCKDUP000001", "Name": "Acme Corp (existing)", "Email": "info@acme.com"},
    }
]

MOCK_ANOMALY_STATS = {
    "Phone": {"sample_size": 50, "null_rate": 0.1, "length_mean": 12, "length_std": 2, "value_frequencies": {}},
}


def get_mock_schema(object_name: str, record_type_id: Optional[str] = None) -> dict:
    fields = MOCK_FIELDS.get(object_name, MOCK_FIELDS["Contact"])
    return {
        "objectName": object_name,
        "label": object_name,
        "recordTypeId": record_type_id,
        "fields": fields,
    }


def mock_extract_candidates(object_name: str, source_text: str) -> dict[str, Any]:
    """Deterministic mock extraction — no Ollama required."""
    text = source_text.strip()
    email = _first_match(r"[\w.+-]+@[\w.-]+\.\w+", text)
    phone = _first_match(r"\+?[\d\s\-().]{10,}", text)
    candidates: dict[str, Any] = {}

    if object_name == "Account":
        company = _first_match(r"(?:Company|Account|Org):\s*(.+)", text) or _guess_company(text)
        candidates = {
            "Name": company or "Acme Corporation",
            "Phone": phone or "555-0100",
            "Website": _first_match(r"https?://\S+", text) or "https://acme.example.com",
            "Industry": "Technology",
            "Description": text[:500] if text else None,
        }
    elif object_name == "Contact":
        first, last = _guess_name(text)
        candidates = {
            "FirstName": first or "Jane",
            "LastName": last or "Doe",
            "Email": email or "jane.doe@example.com",
            "Phone": phone or "555-0199",
            "Title": _first_match(r"(?:Title|Role):\s*(.+)", text) or "Director of Operations",
            "LeadSource": "Web",
        }
    elif object_name == "Lead":
        first, last = _guess_name(text)
        candidates = {
            "Company": _guess_company(text) or "Example Industries",
            "FirstName": first or "Alex",
            "LastName": last or "Rivera",
            "Email": email or "alex@example.com",
            "Status": "Open - Not Contacted",
        }
    elif object_name == "Opportunity":
        candidates = {
            "Name": _first_match(r"(?:Deal|Opportunity):\s*(.+)", text) or "New Enterprise Deal",
            "StageName": "Prospecting",
            "Amount": 50000,
            "CloseDate": "2026-06-30",
        }
    else:
        candidates = {"Name": "Mock Record"}

    return {"raw_output": json.dumps(candidates), "candidates": candidates}


def mock_insert_record_id(object_name: str) -> str:
    prefixes = {"Account": "001", "Contact": "003", "Lead": "00Q", "Opportunity": "006"}
    prefix = prefixes.get(object_name, "001")
    return f"{prefix}MOCK{object_name[:3].upper()}00001"


def _first_match(pattern: str, text: str) -> Optional[str]:
    m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    return m.group(1).strip() if m and m.lastindex else (m.group(0).strip() if m else None)


def _guess_name(text: str) -> tuple[Optional[str], Optional[str]]:
    m = re.search(r"(?:Name|Contact):\s*([A-Z][a-z]+)\s+([A-Z][a-z]+)", text)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"\b([A-Z][a-z]+)\s+([A-Z][a-z]+)\b", text)
    if m:
        return m.group(1), m.group(2)
    return None, None


def _guess_company(text: str) -> Optional[str]:
    m = re.search(r"(?:Company|Account|from)\s*:?\s*([^\n,]+)", text, re.IGNORECASE)
    return m.group(1).strip() if m else None

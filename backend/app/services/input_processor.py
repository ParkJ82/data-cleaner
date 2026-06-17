from __future__ import annotations

import io
import logging
import mimetypes
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import fitz
import pandas as pd
from docx import Document
from PIL import Image

from app.config import get_settings
from app.utils.encryption import encrypt_value

logger = logging.getLogger(__name__)
settings = get_settings()

STORAGE_ROOT = Path("./data/uploads")
STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


def detect_source_type(filename: str, content_type: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".csv",):
        return "csv"
    if ext in (".xlsx", ".xls"):
        return "spreadsheet"
    if ext in (".docx",):
        return "docx"
    if ext in (".pdf",):
        return "pdf"
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        return "image"
    if content_type.startswith("text/"):
        return "text"
    return "text"


def _parse_csv(content: bytes) -> tuple[str, bool]:
    df = pd.read_csv(io.BytesIO(content))
    text = df.to_string(index=False)
    return text, False


def _parse_xlsx(content: bytes) -> tuple[str, bool]:
    df = pd.read_excel(io.BytesIO(content), engine="openpyxl")
    text = df.to_string(index=False)
    return text, False


def _parse_docx(content: bytes) -> tuple[str, bool]:
    doc = Document(io.BytesIO(content))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return text, False


def _parse_pdf(content: bytes) -> tuple[str, bool, list[bytes] | None]:
    doc = fitz.open(stream=content, filetype="pdf")
    texts = []
    for page in doc:
        texts.append(page.get_text())
    full_text = "\n\n".join(texts).strip()
    if len(full_text) > 50:
        return full_text, False, None
    images: list[bytes] = []
    for page in doc:
        pix = page.get_pixmap(dpi=150)
        images.append(pix.tobytes("png"))
    return "", True, images


def _parse_image(content: bytes) -> tuple[str, bool, list[bytes]]:
    return "", True, [content]


async def store_file(session_id: str, filename: str, content: bytes, content_type: str) -> dict:
    file_id = str(uuid.uuid4())
    source_type = detect_source_type(filename, content_type)
    storage_path = STORAGE_ROOT / session_id / f"{file_id}_{filename}"
    storage_path.parent.mkdir(parents=True, exist_ok=True)

    import base64

    encrypted = encrypt_value(base64.b64encode(content).decode())
    storage_path.write_text(encrypted)

    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.file_retention_hours)
    return {
        "id": file_id,
        "filename": filename,
        "content_type": content_type,
        "storage_path": str(storage_path),
        "source_type": source_type,
        "expires_at": expires_at,
    }


def load_file_content(storage_path: str) -> bytes:
    import base64

    from app.utils.encryption import decrypt_value

    encrypted = Path(storage_path).read_text()
    return base64.b64decode(decrypt_value(encrypted))


def preprocess_input(
    source_type: str, content: bytes, filename: str = ""
) -> dict:
    """Returns {text, needs_vision, images, preview_type, preview_content}"""
    result: dict = {
        "text": "",
        "needs_vision": False,
        "images": [],
        "preview_type": source_type,
        "preview_content": "",
    }

    if source_type == "text":
        result["text"] = content.decode("utf-8", errors="replace")
        result["preview_content"] = result["text"]
    elif source_type == "csv":
        text, _ = _parse_csv(content)
        result["text"] = text
        result["preview_content"] = text
        result["preview_type"] = "table"
    elif source_type == "spreadsheet":
        text, _ = _parse_xlsx(content)
        result["text"] = text
        result["preview_content"] = text
        result["preview_type"] = "table"
    elif source_type == "docx":
        text, _ = _parse_docx(content)
        result["text"] = text
        result["preview_content"] = text
    elif source_type == "pdf":
        text, needs_vision, images = _parse_pdf(content)
        result["text"] = text
        result["needs_vision"] = needs_vision
        result["images"] = images or []
        if needs_vision:
            result["preview_type"] = "pdf_images"
            result["preview_content"] = "scanned_pdf"
        else:
            result["preview_content"] = text
    elif source_type == "image":
        text, needs_vision, images = _parse_image(content)
        result["needs_vision"] = needs_vision
        result["images"] = images
        result["preview_type"] = "image"
        result["preview_content"] = "image"
    else:
        result["text"] = content.decode("utf-8", errors="replace")
        result["preview_content"] = result["text"]

    return result

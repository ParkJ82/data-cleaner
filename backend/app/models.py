from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    sf_user_id: Mapped[str] = mapped_column(String(18))
    sf_org_id: Mapped[str] = mapped_column(String(18))
    sf_instance_url: Mapped[str] = mapped_column(String(255))
    access_token_enc: Mapped[str] = mapped_column(Text)
    refresh_token_enc: Mapped[str] = mapped_column(Text)
    sf_username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class OAuthState(Base):
    __tablename__ = "oauth_states"

    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    code_verifier: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MetadataCache(Base):
    __tablename__ = "metadata_cache"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    org_id: Mapped[str] = mapped_column(String(18), index=True)
    object_name: Mapped[str] = mapped_column(String(255))
    record_type_id: Mapped[Optional[str]] = mapped_column(String(18), nullable=True)
    describe_json: Mapped[str] = mapped_column(Text)
    cached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(128))
    storage_path: Mapped[str] = mapped_column(String(1024))
    source_type: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExtractionAttempt(Base):
    __tablename__ = "extraction_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    sf_user_id: Mapped[str] = mapped_column(String(18))
    sf_org_id: Mapped[str] = mapped_column(String(18))
    object_name: Mapped[str] = mapped_column(String(255))
    record_type_id: Mapped[Optional[str]] = mapped_column(String(18), nullable=True)
    source_type: Mapped[str] = mapped_column(String(64))
    file_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_ai_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    candidate_values: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_edits_diff: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validation_results: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duplicate_warnings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    anomaly_warnings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence_signals: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    approval_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resulting_record_id: Mapped[Optional[str]] = mapped_column(String(18), nullable=True)
    insert_result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class FieldStatistics(Base):
    __tablename__ = "field_statistics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    org_id: Mapped[str] = mapped_column(String(18), index=True)
    object_name: Mapped[str] = mapped_column(String(255))
    field_name: Mapped[str] = mapped_column(String(255))
    stats_json: Mapped[str] = mapped_column(Text)
    sample_size: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

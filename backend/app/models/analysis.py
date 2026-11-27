import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Identity, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDMixin, utcnow


class DiffResult(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "diff_results"

    old_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("label_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    new_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("label_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text_changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    barcode_changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    layout_changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    redline_image_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ssim_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)


class ImpactAnalysis(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "impact_analyses"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger_change: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    affected: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)


class AuditLog(Base, UUIDMixin):
    __tablename__ = "audit_logs"

    seq: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=False),
        unique=True,
        nullable=False,
        index=True,
    )
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

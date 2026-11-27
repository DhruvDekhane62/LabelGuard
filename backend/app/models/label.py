import uuid
from typing import Any, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDMixin


class Label(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "labels"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    market_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("markets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    language_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("languages.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    label_type: Mapped[str] = mapped_column(String(32), nullable=False)

    product = relationship("Product", back_populates="labels")
    market = relationship("Market", back_populates="labels")
    language = relationship("Language", back_populates="labels")
    versions: Mapped[list["LabelVersion"]] = relationship(
        "LabelVersion",
        back_populates="label",
        cascade="all, delete-orphan",
        order_by="LabelVersion.created_at",
    )


class LabelVersion(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "label_versions"

    label_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_no: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    rendered_image_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_fields: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="Draft", nullable=False, index=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    label = relationship("Label", back_populates="versions")
    elements: Mapped[list["LabelElement"]] = relationship(
        "LabelElement", back_populates="label_version", cascade="all, delete-orphan"
    )
    findings = relationship(
        "Finding", back_populates="label_version", cascade="all, delete-orphan"
    )
    approvals = relationship(
        "Approval", back_populates="label_version", cascade="all, delete-orphan"
    )


class LabelElement(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "label_elements"

    label_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("label_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    element_type: Mapped[str] = mapped_column(String(32), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    bbox: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_field_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    rule_id_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    approval_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("approvals.id", ondelete="SET NULL"), nullable=True
    )
    embedding: Mapped[Optional[list[float]]] = mapped_column(Vector(1536), nullable=True)

    label_version = relationship("LabelVersion", back_populates="elements")

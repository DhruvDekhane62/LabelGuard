from typing import Any, Optional

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDMixin


class Product(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_no: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    manufacturer: Mapped[str] = mapped_column(String(255), nullable=False)
    device_class: Mapped[str] = mapped_column(String(32), nullable=False)
    udi_di: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    gudid_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sterile: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    single_use: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    shelf_life_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    master_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    labels: Mapped[list["Label"]] = relationship(
        "Label", back_populates="product", cascade="all, delete-orphan"
    )


class Market(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "markets"

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    regulation_set: Mapped[str] = mapped_column(String(255), nullable=False)
    required_languages: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    labels: Mapped[list["Label"]] = relationship("Label", back_populates="market")


class Language(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "languages"

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)

    labels: Mapped[list["Label"]] = relationship("Label", back_populates="language")

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, SmallInteger, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Property(Base):
    """Multi-tenant short-term rental property with IANA timezone and checkout hour."""

    __tablename__ = "properties"
    __table_args__ = (
        UniqueConstraint("tenant_id", "external_ref", name="uq_properties_tenant_external_ref"),
        CheckConstraint(
            "default_checkout_hour >= 0 AND default_checkout_hour <= 23",
            name="ck_properties_default_checkout_hour_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    external_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    default_checkout_hour: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

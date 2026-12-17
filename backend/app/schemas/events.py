import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, model_validator


def _reject_float(value: Any) -> Any:
    """Reject binary float inputs for monetary fields to prevent precision drift."""
    if isinstance(value, float):
        raise ValueError("Monetary amounts must be decimal strings or integers, not float")
    return value


StrictDecimal = Annotated[Decimal, BeforeValidator(_reject_float)]


class EventPayload(BaseModel):
    """Canonical event payload with required property reference and strict money fields."""

    model_config = ConfigDict(extra="allow")

    property_external_ref: str = Field(..., min_length=1, max_length=128)
    reservation_external_ref: str | None = Field(default=None, min_length=1, max_length=128)
    total_amount: StrictDecimal | None = None


class CanonicalEventIn(BaseModel):
    """Canonical inbound event envelope for POST /api/v1/events."""

    tenant_id: str = Field(..., min_length=1, max_length=64)
    source: str = Field(..., min_length=1, max_length=64)
    event_id: str = Field(..., min_length=1, max_length=128)
    sequence_ts: AwareDatetime
    event_type: str = Field(..., min_length=1, max_length=64)
    payload: EventPayload

    @model_validator(mode="after")
    def _require_reservation_ref_for_reservation_events(self) -> "CanonicalEventIn":
        if self.event_type.startswith("reservation.") and not self.payload.reservation_external_ref:
            raise ValueError("reservation_external_ref is required for reservation.* events")
        return self


class EventIngestionOut(BaseModel):
    """Response contract for event ingestion."""

    status: Literal["processed", "duplicate_ignored", "out_of_order_flagged"]
    event_id: str
    tenant_id: str
    id: uuid.UUID | None = None


class WebhookEventOut(BaseModel):
    """Response contract for audited webhook event records."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: str
    source: str
    event_id: str
    event_type: str
    sequence_ts: AwareDatetime
    payload_json: dict[str, Any]
    status: str
    processed_at: AwareDatetime

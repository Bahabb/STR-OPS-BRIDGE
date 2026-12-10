from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.property import Property
from app.models.webhook_event import WebhookEvent
from app.schemas.events import CanonicalEventIn, EventIngestionOut


class PropertyNotFoundError(Exception):
    """Raised when no Property exists for (tenant_id, property_external_ref)."""


async def ingest_event(session: AsyncSession, event: CanonicalEventIn) -> EventIngestionOut:
    """Validate tenant property ownership and atomically ingest a canonical webhook event."""
    prop_id = await session.scalar(
        select(Property.id).where(
            Property.tenant_id == event.tenant_id,
            Property.external_ref == event.payload.property_external_ref,
        )
    )
    if prop_id is None:
        raise PropertyNotFoundError(
            f"Property '{event.payload.property_external_ref}' "
            f"not found for tenant '{event.tenant_id}'"
        )

    stmt = (
        pg_insert(WebhookEvent)
        .values(
            tenant_id=event.tenant_id,
            source=event.source,
            event_id=event.event_id,
            event_type=event.event_type,
            sequence_ts=event.sequence_ts.astimezone(UTC),
            payload_json=event.payload.model_dump(mode="json"),
            status="processed",
            processed_at=datetime.now(UTC),
        )
        .on_conflict_do_nothing(constraint="uq_webhook_events_idempotency")
        .returning(WebhookEvent.id)
    )
    inserted_id = await session.scalar(stmt)
    await session.commit()

    if inserted_id is None:
        return EventIngestionOut(
            status="duplicate_ignored",
            event_id=event.event_id,
            tenant_id=event.tenant_id,
        )

    return EventIngestionOut(
        status="processed",
        event_id=event.event_id,
        tenant_id=event.tenant_id,
        id=inserted_id,
    )

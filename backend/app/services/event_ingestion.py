from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func, select, text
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

    event_ts_utc = event.sequence_ts.astimezone(UTC)
    target_status: Literal["processed", "out_of_order_flagged"] = "processed"

    if event.event_type.startswith("reservation."):
        reservation_ref = event.payload.reservation_external_ref
        lock_key = f"{event.tenant_id}:{reservation_ref}"
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": lock_key},
        )
        last_event_ts = await session.scalar(
            select(func.max(WebhookEvent.sequence_ts)).where(
                WebhookEvent.tenant_id == event.tenant_id,
                WebhookEvent.status == "processed",
                WebhookEvent.payload_json["reservation_external_ref"].astext == reservation_ref,
            )
        )
        if last_event_ts is not None and event_ts_utc < last_event_ts:
            target_status = "out_of_order_flagged"

    stmt = (
        pg_insert(WebhookEvent)
        .values(
            tenant_id=event.tenant_id,
            source=event.source,
            event_id=event.event_id,
            event_type=event.event_type,
            sequence_ts=event_ts_utc,
            payload_json=event.payload.model_dump(mode="json"),
            status=target_status,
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
        status=target_status,
        event_id=event.event_id,
        tenant_id=event.tenant_id,
        id=inserted_id,
    )


async def list_events(
    session: AsyncSession,
    tenant_id: str,
    limit: int = 100,
) -> list[WebhookEvent]:
    """Return webhook events scoped strictly to tenant_id, ordered newest-first."""
    stmt = (
        select(WebhookEvent)
        .where(WebhookEvent.tenant_id == tenant_id)
        .order_by(WebhookEvent.processed_at.desc(), WebhookEvent.sequence_ts.desc())
        .limit(limit)
    )
    result = await session.scalars(stmt)
    return list(result.all())

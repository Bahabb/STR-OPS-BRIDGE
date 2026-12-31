from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cleaning_task import CleaningTask
from app.models.conflict_review_item import ConflictReviewItem
from app.models.property import Property
from app.models.reservation import Reservation
from app.models.webhook_event import WebhookEvent
from app.schemas.events import CanonicalEventIn


class ReservationNotFoundError(Exception):
    """Raised when a reservation modification/cancellation targets an unknown reservation."""


def _compute_cleaning_schedule(
    checkout_utc: datetime,
    tz_name: str,
    default_checkout_hour: int,
) -> tuple[datetime, str]:
    """Compute scheduled_start_utc and property_local_time in Property.timezone."""
    tz = ZoneInfo(tz_name)
    scheduled_utc = checkout_utc.astimezone(UTC)
    local_dt = scheduled_utc.astimezone(tz)
    if (
        scheduled_utc.hour == 0
        and scheduled_utc.minute == 0
        and scheduled_utc.second == 0
        and scheduled_utc.microsecond == 0
    ):
        local_dt = local_dt.replace(hour=default_checkout_hour, minute=0, second=0, microsecond=0)
        scheduled_utc = local_dt.astimezone(UTC)
    return scheduled_utc, local_dt.isoformat()


def _parse_iso_utc(value: object) -> datetime:
    if isinstance(value, datetime):
        return value.astimezone(UTC)
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    raise ValueError(f"Invalid timestamp: {value!r}")


async def reconcile_reservation_event(
    session: AsyncSession,
    prop: Property,
    webhook_event: WebhookEvent,
    event: CanonicalEventIn,
) -> None:
    """Atomically reconcile Reservation and CleaningTask for reservation.* events."""
    payload = event.payload
    extra = payload.model_extra or {}
    reservation_ref = payload.reservation_external_ref
    assert reservation_ref is not None
    event_ts_utc = event.sequence_ts.astimezone(UTC)

    res = await session.scalar(
        select(Reservation)
        .where(
            Reservation.tenant_id == event.tenant_id,
            Reservation.external_ref == reservation_ref,
        )
        .with_for_update()
    )

    if event.event_type == "reservation.confirmed":
        checkin_utc = (
            _parse_iso_utc(extra["checkin_utc"]) if "checkin_utc" in extra else event_ts_utc
        )
        checkout_utc = (
            _parse_iso_utc(extra["checkout_utc"]) if "checkout_utc" in extra else event_ts_utc
        )
        total_amount = payload.total_amount if payload.total_amount is not None else Decimal("0.00")
        currency = str(extra.get("currency", "USD"))
        guest_name = str(extra.get("guest_name", "Unknown Guest"))

        if res is None:
            res = Reservation(
                tenant_id=event.tenant_id,
                property_id=prop.id,
                external_ref=reservation_ref,
                guest_name=guest_name,
                checkin_utc=checkin_utc,
                checkout_utc=checkout_utc,
                status="confirmed",
                total_amount=total_amount,
                currency=currency,
                last_event_ts=event_ts_utc,
                updated_at=datetime.now(UTC),
            )
            session.add(res)
            await session.flush()

            scheduled_utc, local_time = _compute_cleaning_schedule(
                checkout_utc, prop.timezone, prop.default_checkout_hour
            )
            session.add(
                CleaningTask(
                    tenant_id=event.tenant_id,
                    property_id=prop.id,
                    reservation_id=res.id,
                    scheduled_start_utc=scheduled_utc,
                    property_local_time=local_time,
                    status="scheduled",
                )
            )
        return

    if res is None:
        raise ReservationNotFoundError(
            f"Reservation '{reservation_ref}' not found for tenant '{event.tenant_id}'"
        )

    task = await session.scalar(
        select(CleaningTask)
        .where(
            CleaningTask.tenant_id == event.tenant_id,
            CleaningTask.reservation_id == res.id,
        )
        .with_for_update()
    )

    if event.event_type in ("reservation.extended", "reservation.modified"):
        if "checkout_utc" in extra:
            res.checkout_utc = _parse_iso_utc(extra["checkout_utc"])
        if payload.total_amount is not None:
            res.total_amount = payload.total_amount
        res.status = "modified"
        res.last_event_ts = event_ts_utc
        res.updated_at = datetime.now(UTC)

        if task is not None:
            if task.status in ("scheduled", "rescheduled"):
                scheduled_utc, local_time = _compute_cleaning_schedule(
                    res.checkout_utc, prop.timezone, prop.default_checkout_hour
                )
                task.scheduled_start_utc = scheduled_utc
                task.property_local_time = local_time
                task.status = "rescheduled"
            elif task.status in ("in_progress", "completed"):
                session.add(
                    ConflictReviewItem(
                        tenant_id=event.tenant_id,
                        property_id=prop.id,
                        reservation_id=res.id,
                        webhook_event_id=webhook_event.id,
                        conflict_type="post_cleaning_modification",
                        urgency="high",
                        suggested_action=(
                            f"Reservation '{reservation_ref}' modified while cleaning task "
                            f"is '{task.status}'. Review and reschedule manually if needed."
                        ),
                        status="open",
                    )
                )
    elif event.event_type == "reservation.cancelled":
        res.status = "cancelled"
        res.last_event_ts = event_ts_utc
        res.updated_at = datetime.now(UTC)

        if task is not None:
            if task.status in ("scheduled", "rescheduled"):
                task.status = "cancelled"
            elif task.status in ("in_progress", "completed"):
                session.add(
                    ConflictReviewItem(
                        tenant_id=event.tenant_id,
                        property_id=prop.id,
                        reservation_id=res.id,
                        webhook_event_id=webhook_event.id,
                        conflict_type="post_cleaning_modification",
                        urgency="high",
                        suggested_action=(
                            f"Reservation '{reservation_ref}' cancelled while cleaning task "
                            f"is '{task.status}'. Review cleaner payout/status."
                        ),
                        status="open",
                    )
                )

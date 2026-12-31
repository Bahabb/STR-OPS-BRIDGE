from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.main import app
from app.models.cleaning_task import CleaningTask
from app.models.conflict_review_item import ConflictReviewItem
from app.models.property import Property
from app.models.reservation import Reservation


@asynccontextmanager
async def _client_for_session(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_reservation_confirmed_creates_reservation_and_cleaning_task(
    db_session: AsyncSession,
) -> None:
    prop = Property(
        tenant_id="tenant_a",
        external_ref="prop_1",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        resp = await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_001",
            "sequence_ts": "2026-12-10T10:00:00Z",
            "event_type": "reservation.confirmed",
            "payload": {
                "property_external_ref": "prop_1",
                "reservation_external_ref": "res_7_001",
                "guest_name": "Alice Smith",
                "checkin_utc": "2026-12-15T14:00:00Z",
                "checkout_utc": "2026-12-18T10:00:00Z",
                "total_amount": "300.00",
                "currency": "USD",
            },
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "processed"

    res = await db_session.scalar(
        select(Reservation).where(
            Reservation.tenant_id == "tenant_a",
            Reservation.external_ref == "res_7_001",
        )
    )
    assert res is not None
    assert res.status == "confirmed"
    assert res.total_amount == Decimal("300.00")

    task = await db_session.scalar(
        select(CleaningTask).where(CleaningTask.reservation_id == res.id)
    )
    assert task is not None
    assert task.status == "scheduled"
    assert task.scheduled_start_utc == datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
    assert "2026-12-18T11:00:00+01:00" in task.property_local_time


@pytest.mark.asyncio
async def test_reservation_extended_and_cancelled_updates_cleaning_task(
    db_session: AsyncSession,
) -> None:
    prop = Property(
        tenant_id="tenant_a",
        external_ref="prop_2",
        name="Paris Loft",
        timezone="Europe/Paris",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_002a",
            "sequence_ts": "2026-12-10T10:00:00Z",
            "event_type": "reservation.confirmed",
            "payload": {
                "property_external_ref": "prop_2",
                "reservation_external_ref": "res_7_002",
                "guest_name": "Bob Jones",
                "checkin_utc": "2026-12-20T14:00:00Z",
                "checkout_utc": "2026-12-22T10:00:00Z",
                "total_amount": "200.00",
                "currency": "EUR",
            },
        },
    )

        ext_resp = await client.post(
            "/api/v1/events",
            json={
                "tenant_id": "tenant_a",
                "source": "sample_pms",
                "event_id": "evt_7_002b",
                "sequence_ts": "2026-12-10T11:00:00Z",
                "event_type": "reservation.extended",
                "payload": {
                    "property_external_ref": "prop_2",
                    "reservation_external_ref": "res_7_002",
                    "checkout_utc": "2026-12-24T10:00:00Z",
                    "total_amount": "400.00",
                },
            },
        )
        assert ext_resp.status_code == 200

    res = await db_session.scalar(
        select(Reservation).where(Reservation.external_ref == "res_7_002")
    )
    assert res is not None
    assert res.status == "modified"
    assert res.total_amount == Decimal("400.00")

    task = await db_session.scalar(
        select(CleaningTask).where(CleaningTask.reservation_id == res.id)
    )
    assert task is not None
    assert task.status == "rescheduled"
    assert task.scheduled_start_utc == datetime(2026, 12, 24, 10, 0, tzinfo=UTC)

    async with _client_for_session(db_session) as client:
        cancel_resp = await client.post(
            "/api/v1/events",
            json={
                "tenant_id": "tenant_a",
                "source": "sample_pms",
                "event_id": "evt_7_002c",
                "sequence_ts": "2026-12-10T12:00:00Z",
                "event_type": "reservation.cancelled",
                "payload": {
                    "property_external_ref": "prop_2",
                    "reservation_external_ref": "res_7_002",
                },
            },
        )
        assert cancel_resp.status_code == 200

    await db_session.refresh(res)
    await db_session.refresh(task)
    assert res.status == "cancelled"
    assert task.status == "cancelled"


@pytest.mark.asyncio
async def test_completed_cleaning_protected_and_opens_conflict(
    db_session: AsyncSession,
) -> None:
    prop = Property(
        tenant_id="tenant_a",
        external_ref="prop_3",
        name="Protected Villa",
        timezone="UTC",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_003a",
            "sequence_ts": "2026-12-10T10:00:00Z",
            "event_type": "reservation.confirmed",
            "payload": {
                "property_external_ref": "prop_3",
                "reservation_external_ref": "res_7_003",
                "guest_name": "Carol",
                "checkin_utc": "2026-12-11T14:00:00Z",
                "checkout_utc": "2026-12-12T11:00:00Z",
                "total_amount": "150.00",
                "currency": "USD",
            },
        },
    )

    task = await db_session.scalar(
        select(CleaningTask).where(CleaningTask.tenant_id == "tenant_a")
    )
    assert task is not None
    task.status = "completed"
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        resp = await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_003b",
            "sequence_ts": "2026-12-10T12:00:00Z",
            "event_type": "reservation.cancelled",
            "payload": {
                "property_external_ref": "prop_3",
                "reservation_external_ref": "res_7_003",
            },
        },
    )
    assert resp.status_code == 200

    await db_session.refresh(task)
    assert task.status == "completed"

    conflict = await db_session.scalar(
        select(ConflictReviewItem).where(
            ConflictReviewItem.tenant_id == "tenant_a",
            ConflictReviewItem.conflict_type == "post_cleaning_modification",
        )
    )
    assert conflict is not None
    assert conflict.status == "open"


@pytest.mark.asyncio
async def test_unknown_reservation_on_modify_returns_404(
    db_session: AsyncSession,
) -> None:
    prop = Property(
        tenant_id="tenant_a",
        external_ref="prop_4",
        name="Missing Res Prop",
        timezone="UTC",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        resp = await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_004",
            "sequence_ts": "2026-12-10T12:00:00Z",
            "event_type": "reservation.cancelled",
            "payload": {
                "property_external_ref": "prop_4",
                "reservation_external_ref": "nonexistent_res",
            },
        },
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_out_of_order_reservation_opens_conflict_and_does_not_mutate(
    db_session: AsyncSession,
) -> None:
    prop = Property(
        tenant_id="tenant_a",
        external_ref="prop_5",
        name="OOO Prop",
        timezone="UTC",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()

    async with _client_for_session(db_session) as client:
        await client.post(
        "/api/v1/events",
        json={
            "tenant_id": "tenant_a",
            "source": "sample_pms",
            "event_id": "evt_7_005a",
            "sequence_ts": "2026-12-10T12:00:00Z",
            "event_type": "reservation.confirmed",
            "payload": {
                "property_external_ref": "prop_5",
                "reservation_external_ref": "res_7_005",
                "guest_name": "Dave",
                "checkin_utc": "2026-12-15T14:00:00Z",
                "checkout_utc": "2026-12-18T11:00:00Z",
                "total_amount": "250.00",
                "currency": "USD",
            },
        },
    )

        ooo_resp = await client.post(
            "/api/v1/events",
            json={
                "tenant_id": "tenant_a",
                "source": "sample_pms",
                "event_id": "evt_7_005b",
                "sequence_ts": "2026-12-10T09:00:00Z",
                "event_type": "reservation.cancelled",
                "payload": {
                    "property_external_ref": "prop_5",
                    "reservation_external_ref": "res_7_005",
                },
            },
        )
        assert ooo_resp.status_code == 200
        assert ooo_resp.json()["status"] == "out_of_order_flagged"

    res = await db_session.scalar(
        select(Reservation).where(Reservation.external_ref == "res_7_005")
    )
    assert res is not None
    assert res.status == "confirmed"

    conflict = await db_session.scalar(
        select(ConflictReviewItem).where(
            ConflictReviewItem.tenant_id == "tenant_a",
            ConflictReviewItem.conflict_type == "out_of_order_event",
        )
    )
    assert conflict is not None
    assert conflict.status == "open"

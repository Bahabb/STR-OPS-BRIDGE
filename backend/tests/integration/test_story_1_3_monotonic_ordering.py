from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.main import app
from app.models.property import Property
from app.models.webhook_event import WebhookEvent


def _make_reservation_event(
    *,
    tenant_id: str = "tenant_a",
    source: str = "pms_a",
    event_id: str,
    sequence_ts: str,
    event_type: str = "reservation.confirmed",
    property_external_ref: str = "prop_101",
    reservation_external_ref: str | None = "res_101",
) -> dict[str, object]:
    payload: dict[str, object] = {
        "property_external_ref": property_external_ref,
        "total_amount": "199.50",
    }
    if reservation_external_ref is not None:
        payload["reservation_external_ref"] = reservation_external_ref
    return {
        "tenant_id": tenant_id,
        "source": source,
        "event_id": event_id,
        "sequence_ts": sequence_ts,
        "event_type": event_type,
        "payload": payload,
    }


async def _seed_property(db_session: AsyncSession, tenant_id: str = "tenant_a") -> None:
    prop = Property(
        tenant_id=tenant_id,
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop)
    await db_session.commit()


@pytest.mark.asyncio
async def test_in_order_events_are_both_processed(db_session: AsyncSession) -> None:
    """Increasing sequence_ts for the same reservation results in 'processed' for both."""
    await _seed_property(db_session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_1",
                    sequence_ts="2026-12-10T10:00:00Z",
                    event_type="reservation.confirmed",
                ),
            )
            r2 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_2",
                    sequence_ts="2026-12-10T11:00:00Z",
                    event_type="reservation.modified",
                ),
            )
        assert r1.status_code == 200
        assert r1.json()["status"] == "processed"
        assert r2.status_code == 200
        assert r2.json()["status"] == "processed"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_equal_timestamp_event_is_processed(db_session: AsyncSession) -> None:
    """Equal sequence_ts (>= last_event_ts) is accepted as 'processed'."""
    await _seed_property(db_session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_eq_1",
                    sequence_ts="2026-12-10T10:00:00Z",
                    event_type="reservation.confirmed",
                ),
            )
            r2 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_eq_2",
                    sequence_ts="2026-12-10T10:00:00Z",
                    event_type="reservation.modified",
                ),
            )
        assert r1.status_code == 200
        assert r1.json()["status"] == "processed"
        assert r2.status_code == 200
        assert r2.json()["status"] == "processed"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_out_of_order_event_across_types_is_flagged(db_session: AsyncSession) -> None:
    """Older sequence_ts across different reservation.* event_types is 'out_of_order_flagged'."""
    await _seed_property(db_session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_newer",
                    sequence_ts="2026-12-10T12:00:00Z",
                    event_type="reservation.confirmed",
                ),
            )
            r2 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_older",
                    sequence_ts="2026-12-10T09:00:00Z",
                    event_type="reservation.modified",
                ),
            )
        assert r1.status_code == 200
        assert r1.json()["status"] == "processed"
        assert r2.status_code == 200
        assert r2.json()["status"] == "out_of_order_flagged"

        persisted = await db_session.scalar(
            select(WebhookEvent).where(WebhookEvent.event_id == "evt_older")
        )
        assert persisted is not None
        assert persisted.status == "out_of_order_flagged"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_unrelated_reservation_not_flagged_by_other_reservation(
    db_session: AsyncSession,
) -> None:
    """Ordering is scoped per (tenant_id, reservation_external_ref)."""
    await _seed_property(db_session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_res_a",
                    sequence_ts="2026-12-10T12:00:00Z",
                    reservation_external_ref="res_101",
                ),
            )
            r2 = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_res_b",
                    sequence_ts="2026-12-10T09:00:00Z",
                    reservation_external_ref="res_202",
                ),
            )
        assert r1.status_code == 200
        assert r1.json()["status"] == "processed"
        assert r2.status_code == 200
        assert r2.json()["status"] == "processed"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_reservation_event_missing_reservation_ref_returns_422(
    db_session: AsyncSession,
) -> None:
    """reservation.* event without reservation_external_ref is rejected with 422."""
    await _seed_property(db_session)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/events",
                json=_make_reservation_event(
                    event_id="evt_missing_ref",
                    sequence_ts="2026-12-10T10:00:00Z",
                    reservation_external_ref=None,
                ),
            )
        assert resp.status_code == 422
        count = await db_session.scalar(select(func.count()).select_from(WebhookEvent))
        assert count == 0
    finally:
        app.dependency_overrides.clear()

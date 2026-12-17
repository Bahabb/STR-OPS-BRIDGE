import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.property import Property
from app.models.webhook_event import WebhookEvent


@pytest.mark.asyncio
async def test_get_events_scoped_to_tenant_and_newest_first(
    db_session: AsyncSession,
) -> None:
    """GET /api/v1/events returns only the requested tenant's events ordered newest-first."""
    now = datetime.now(UTC)

    prop_a = Property(
        tenant_id="tenant-alpha",
        external_ref="prop-a1",
        name="Alpha Loft",
        default_checkout_hour=11,
        timezone="UTC",
    )
    prop_b = Property(
        tenant_id="tenant-beta",
        external_ref="prop-b1",
        name="Beta Villa",
        default_checkout_hour=11,
        timezone="UTC",
    )
    db_session.add_all([prop_a, prop_b])
    await db_session.flush()

    older = WebhookEvent(
        id=uuid.uuid4(),
        tenant_id="tenant-alpha",
        source="guesty",
        event_id="evt-older",
        event_type="reservation.created",
        sequence_ts=now - timedelta(minutes=10),
        payload_json={"property_external_ref": "prop-a1", "reservation_external_ref": "res-1"},
        status="processed",
        processed_at=now - timedelta(minutes=10),
    )
    newer = WebhookEvent(
        id=uuid.uuid4(),
        tenant_id="tenant-alpha",
        source="guesty",
        event_id="evt-newer",
        event_type="reservation.updated",
        sequence_ts=now - timedelta(minutes=1),
        payload_json={"property_external_ref": "prop-a1", "reservation_external_ref": "res-1"},
        status="out_of_order_flagged",
        processed_at=now - timedelta(minutes=1),
    )
    other_tenant = WebhookEvent(
        id=uuid.uuid4(),
        tenant_id="tenant-beta",
        source="hostaway",
        event_id="evt-beta-1",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"property_external_ref": "prop-b1", "reservation_external_ref": "res-9"},
        status="processed",
        processed_at=now,
    )
    db_session.add_all([older, newer, other_tenant])
    await db_session.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/events", params={"tenant_id": "tenant-alpha"})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    assert [item["event_id"] for item in body] == ["evt-newer", "evt-older"]
    assert all(item["tenant_id"] == "tenant-alpha" for item in body)
    assert body[0]["status"] == "out_of_order_flagged"
    assert body[1]["status"] == "processed"


@pytest.mark.asyncio
async def test_get_events_requires_tenant_id() -> None:
    """GET /api/v1/events rejects requests missing tenant_id."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/events")
    assert resp.status_code == 422

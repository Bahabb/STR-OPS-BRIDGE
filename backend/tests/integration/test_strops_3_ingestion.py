import asyncio
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import get_db
from app.main import app
from app.models.property import Property
from app.models.webhook_event import WebhookEvent
from tests.integration.conftest import TEST_DATABASE_URL


def _make_event_payload(
    *,
    tenant_id: str = "tenant_a",
    source: str = "pms_a",
    event_id: str = "evt_100",
    property_external_ref: str = "prop_101",
) -> dict[str, object]:
    return {
        "tenant_id": tenant_id,
        "source": source,
        "event_id": event_id,
        "sequence_ts": "2026-12-10T10:00:00Z",
        "event_type": "reservation.confirmed",
        "payload": {
            "property_external_ref": property_external_ref,
            "reservation_external_ref": "res_101",
            "total_amount": "199.50",
        },
    }


@pytest.mark.asyncio
async def test_ingest_event_returns_404_when_property_missing(db_session: AsyncSession) -> None:
    """Missing property for tenant returns 404 and persists zero WebhookEvents."""
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/v1/events", json=_make_event_payload())
        assert resp.status_code == 404
        count = await db_session.scalar(select(func.count()).select_from(WebhookEvent))
        assert count == 0
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ingest_event_returns_404_on_cross_tenant_property(db_session: AsyncSession) -> None:
    """Cross-tenant property reference returns 404 and persists zero WebhookEvents."""
    prop_a = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop_a)
    await db_session.commit()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/events",
                json=_make_event_payload(tenant_id="tenant_b", property_external_ref="prop_101"),
            )
        assert resp.status_code == 404
        count = await db_session.scalar(select(func.count()).select_from(WebhookEvent))
        assert count == 0
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ingest_event_first_receipt_and_duplicate_retry(db_session: AsyncSession) -> None:
    """First receipt persists 'processed'; duplicate retry returns 'duplicate_ignored'."""
    prop_a = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop_a)
    await db_session.commit()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            payload = _make_event_payload()
            resp1 = await client.post("/api/v1/events", json=payload)
            assert resp1.status_code == 200
            data1 = resp1.json()
            assert data1["status"] == "processed"
            assert data1["event_id"] == "evt_100"

            resp2 = await client.post("/api/v1/events", json=payload)
            assert resp2.status_code == 200
            data2 = resp2.json()
            assert data2["status"] == "duplicate_ignored"
            assert data2["event_id"] == "evt_100"

        count = await db_session.scalar(select(func.count()).select_from(WebhookEvent))
        assert count == 1
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ingest_event_concurrent_duplicates(db_session: AsyncSession) -> None:
    """Concurrent duplicate retries produce 1 processed, rest duplicate_ignored, 1 DB row."""
    prop_a = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop_a)
    await db_session.commit()

    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        payload = _make_event_payload(event_id="evt_concurrent_1")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            responses = await asyncio.gather(
                client.post("/api/v1/events", json=payload),
                client.post("/api/v1/events", json=payload),
                client.post("/api/v1/events", json=payload),
            )
        statuses = [r.json()["status"] for r in responses]
        assert all(r.status_code == 200 for r in responses)
        assert statuses.count("processed") == 1
        assert statuses.count("duplicate_ignored") == 2

        count = await db_session.scalar(select(func.count()).select_from(WebhookEvent))
        assert count == 1
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()

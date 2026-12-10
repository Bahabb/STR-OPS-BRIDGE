from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.property import Property
from app.models.webhook_event import WebhookEvent


@pytest.mark.asyncio
async def test_property_creation_and_tenant_isolation(db_session: AsyncSession) -> None:
    """Verify Property persistence and that different tenants can share external_ref."""
    prop_a = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    prop_b = Property(
        tenant_id="tenant_b",
        external_ref="prop_101",
        name="Paris Loft",
        timezone="Europe/Paris",
        default_checkout_hour=10,
    )
    db_session.add_all([prop_a, prop_b])
    await db_session.commit()

    assert prop_a.id is not None
    assert prop_b.id is not None
    assert prop_a.id != prop_b.id
    assert prop_a.created_at.tzinfo is not None


@pytest.mark.asyncio
async def test_property_unique_constraint_same_tenant(db_session: AsyncSession) -> None:
    """Verify uq_properties_tenant_external_ref rejects duplicate (tenant_id, external_ref)."""
    prop_1 = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Villa Algiers",
        timezone="Africa/Algiers",
        default_checkout_hour=11,
    )
    db_session.add(prop_1)
    await db_session.commit()

    prop_dup = Property(
        tenant_id="tenant_a",
        external_ref="prop_101",
        name="Duplicate Villa",
        timezone="Africa/Algiers",
        default_checkout_hour=12,
    )
    db_session.add(prop_dup)
    with pytest.raises(IntegrityError) as exc_info:
        await db_session.commit()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23505"
    await db_session.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid_hour", [-1, 24])
async def test_property_checkout_hour_check_constraint(
    db_session: AsyncSession, invalid_hour: int
) -> None:
    """Verify CHECK (0 <= default_checkout_hour <= 23) is enforced by PostgreSQL."""
    prop = Property(
        tenant_id="tenant_a",
        external_ref=f"prop_bad_{invalid_hour}",
        name="Invalid Hour Villa",
        timezone="Africa/Algiers",
        default_checkout_hour=invalid_hour,
    )
    db_session.add(prop)
    with pytest.raises(IntegrityError) as exc_info:
        await db_session.commit()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_webhook_event_creation_and_idempotency_scope(db_session: AsyncSession) -> None:
    """Verify WebhookEvent persistence and (tenant_id, source, event_id) uniqueness."""
    now = datetime.now(UTC)
    evt_1 = WebhookEvent(
        tenant_id="tenant_a",
        source="pms_a",
        event_id="evt_123",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"reservation_external_ref": "res_1"},
        status="processed",
        processed_at=now,
    )
    # Different source, same tenant_id & event_id -> allowed
    evt_diff_source = WebhookEvent(
        tenant_id="tenant_a",
        source="pms_b",
        event_id="evt_123",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"reservation_external_ref": "res_1"},
        status="processed",
        processed_at=now,
    )
    # Different tenant, same source & event_id -> allowed
    evt_diff_tenant = WebhookEvent(
        tenant_id="tenant_b",
        source="pms_a",
        event_id="evt_123",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"reservation_external_ref": "res_1"},
        status="processed",
        processed_at=now,
    )
    db_session.add_all([evt_1, evt_diff_source, evt_diff_tenant])
    await db_session.commit()

    # Verify JSONB and TIMESTAMPTZ round-trip from PostgreSQL
    fetched = (
        await db_session.execute(select(WebhookEvent).where(WebhookEvent.id == evt_1.id))
    ).scalar_one()
    assert isinstance(fetched.payload_json, dict)
    assert fetched.payload_json["reservation_external_ref"] == "res_1"
    assert fetched.sequence_ts.tzinfo is not None
    assert fetched.processed_at.tzinfo is not None

    # Exact same (tenant_id, source, event_id) -> UniqueViolation (23505)
    evt_dup = WebhookEvent(
        tenant_id="tenant_a",
        source="pms_a",
        event_id="evt_123",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"reservation_external_ref": "res_1"},
        status="processed",
        processed_at=now,
    )
    db_session.add(evt_dup)
    with pytest.raises(IntegrityError) as exc_info:
        await db_session.commit()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23505"
    await db_session.rollback()

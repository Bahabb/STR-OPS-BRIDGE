import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.db import get_db
from app.main import app
from app.models.webhook_event import WebhookEvent


def test_get_events_unit_returns_serialized_events(monkeypatch) -> None:
    """GET /api/v1/events serializes WebhookEvent records and passes tenant_id."""
    now = datetime.now(UTC)
    sample = WebhookEvent(
        id=uuid.uuid4(),
        tenant_id="tenant-alpha",
        source="guesty",
        event_id="evt-100",
        event_type="reservation.created",
        sequence_ts=now,
        payload_json={"property_external_ref": "prop-1", "reservation_external_ref": "res-1"},
        status="processed",
        processed_at=now,
    )

    mock_list = AsyncMock(return_value=[sample])
    monkeypatch.setattr("app.api.v1.events.list_events", mock_list)

    async def override_get_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            resp = client.get("/api/v1/events", params={"tenant_id": "tenant-alpha", "limit": 25})
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["event_id"] == "evt-100"
    assert data[0]["tenant_id"] == "tenant-alpha"
    assert data[0]["status"] == "processed"
    mock_list.assert_awaited_once()
    _, kwargs = mock_list.call_args
    assert kwargs == {"tenant_id": "tenant-alpha", "limit": 25}

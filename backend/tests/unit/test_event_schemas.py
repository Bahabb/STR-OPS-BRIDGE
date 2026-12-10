from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.events import CanonicalEventIn


def test_canonical_event_valid_with_decimal_string() -> None:
    """Valid canonical event parses AwareDatetime and Decimal money losslessly."""
    evt = CanonicalEventIn(
        tenant_id="tenant_a",
        source="pms_a",
        event_id="evt_001",
        sequence_ts="2026-12-10T10:00:00Z",
        event_type="reservation.confirmed",
        payload={
            "property_external_ref": "prop_101",
            "reservation_external_ref": "res_101",
            "total_amount": "249.99",
        },
    )
    assert evt.sequence_ts == datetime(2026, 12, 10, 10, 0, 0, tzinfo=UTC)
    assert evt.payload.total_amount == Decimal("249.99")


def test_canonical_event_rejects_naive_sequence_ts() -> None:
    """Naive sequence_ts without timezone offset must be rejected."""
    with pytest.raises(ValidationError):
        CanonicalEventIn(
            tenant_id="tenant_a",
            source="pms_a",
            event_id="evt_002",
            sequence_ts="2026-12-10T10:00:00",
            event_type="reservation.confirmed",
            payload={"property_external_ref": "prop_101"},
        )


def test_canonical_event_rejects_float_money() -> None:
    """Float monetary values must be rejected to prevent binary rounding drift."""
    with pytest.raises(ValidationError):
        CanonicalEventIn(
            tenant_id="tenant_a",
            source="pms_a",
            event_id="evt_003",
            sequence_ts="2026-12-10T10:00:00Z",
            event_type="reservation.confirmed",
            payload={
                "property_external_ref": "prop_101",
                "total_amount": 249.99,
            },
        )

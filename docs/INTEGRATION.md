# Sidecar Integration Guide: `str-ops-bridge`

## 1. Overview

`str-ops-bridge` integrates with host STR platforms over a **canonical HTTP/JSON contract** (`POST /api/v1/events`) paired with **thin, swappable adapters** (`adapters/`). Host platforms never couple their internal models to `str-ops-bridge`—adapters translate native host webhooks into the canonical envelope.

---

## 2. Canonical Event Envelope (`POST /api/v1/events`)

Every inbound event MUST conform to this JSON structure:

```json
{
  "tenant_id": "tenant_alpha",
  "source": "sample_pms",
  "event_id": "evt_001",
  "sequence_ts": "2026-12-06T12:00:00Z",
  "event_type": "reservation.confirmed",
  "payload": {
    "property_external_ref": "prop_101",
    "reservation_external_ref": "res_900",
    "guest_name": "Jane Doe",
    "checkin_utc": "2026-12-10T15:00:00Z",
    "checkout_utc": "2026-12-12T11:00:00Z",
    "total_amount": "450.00",
    "currency": "USD"
  }
}
```

### Field Guarantees
* `tenant_id` (`string`, required): Strict multi-tenant isolation key.
* `source` (`string`, required): Adapter/system identifier (e.g., `sample_pms`, `airbnb_adapter`).
* `event_id` (`string`, required): Upstream idempotency key. `(tenant_id, source, event_id)` is unique.
* `sequence_ts` (`ISO-8601 UTC timestamp`, required): Monotonic ordering timestamp. Events older than `reservation.last_event_ts` are flagged as `out_of_order_flagged` and routed to `ConflictReviewItem`.
* `event_type` (`string`, required): Supported domain events:
  * `reservation.confirmed`
  * `reservation.extended` / `reservation.modified`
  * `reservation.cancelled`
* `payload` (`object`, required): Domain-specific fields. Monetary amounts MUST be serialized as decimal strings (e.g. `"450.00"`), never floats.

---

## 3. Thin Adapter Pattern (`adapters/`)

To integrate a new host platform:
1. Subclass `BaseEventAdapter` (introduced in Slice 4).
2. Implement `translate(raw_payload: dict) -> CanonicalEvent`.
3. Forward the canonical event to `POST /api/v1/events`.

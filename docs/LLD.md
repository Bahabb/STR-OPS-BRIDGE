# Low-Level Design (LLD): `str-ops-bridge`

> **Living Document:** This document specifies exact database schemas, constraints, state transitions, and API contracts. It must be updated before implementing each vertical slice.

---

## 1. Database Schema (PostgreSQL 16)

All tables use `UUID` primary keys (`gen_random_uuid()`), `TIMESTAMPTZ` for UTC timestamps, `NUMERIC(12, 2)` for money, and `tenant_id` (`VARCHAR(64)`, `NOT NULL`) for strict multi-tenant isolation.

### 1.1 `properties` (Slice 1)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | Internal property ID |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | Tenant scope |
| `external_ref` | `VARCHAR(128)` | `NOT NULL` | Host platform property ID |
| `name` | `VARCHAR(255)` | `NOT NULL` | Display name |
| `timezone` | `VARCHAR(64)` | `NOT NULL` | IANA timezone (e.g. `Africa/Algiers`, `Europe/Paris`) |
| `default_checkout_hour` | `SMALLINT` | `NOT NULL`, `CHECK (0 <= default_checkout_hour <= 23)` | Local checkout hour |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

* **Unique Constraint:** `uq_properties_tenant_external_ref` on `(tenant_id, external_ref)`

### 1.2 `webhook_events` (Slice 1)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | Tenant scope |
| `source` | `VARCHAR(64)` | `NOT NULL` | e.g. `airbnb_adapter`, `sample_pms` |
| `event_id` | `VARCHAR(128)` | `NOT NULL` | Upstream idempotency key |
| `event_type` | `VARCHAR(64)` | `NOT NULL` | e.g. `reservation.confirmed` |
| `sequence_ts` | `TIMESTAMPTZ` | `NOT NULL` | Event ordering timestamp |
| `payload_json` | `JSONB` | `NOT NULL` | Raw canonical payload |
| `status` | `VARCHAR(32)` | `NOT NULL` | `processed` \| `duplicate_ignored` \| `out_of_order_flagged` |
| `processed_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

* **Unique Constraint:** `uq_webhook_events_idempotency` on `(tenant_id, source, event_id)`

### 1.3 `reservations` (Slice 2)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | Tenant scope |
| `property_id` | `UUID` | `FK -> properties.id`, `NOT NULL` | |
| `external_ref` | `VARCHAR(128)` | `NOT NULL` | Host booking ID |
| `guest_name` | `VARCHAR(255)` | `NOT NULL` | |
| `checkin_utc` | `TIMESTAMPTZ` | `NOT NULL` | |
| `checkout_utc` | `TIMESTAMPTZ` | `NOT NULL` | |
| `status` | `VARCHAR(32)` | `NOT NULL` | `confirmed` \| `modified` \| `checked_in` \| `checked_out` \| `cancelled` |
| `total_amount` | `NUMERIC(12, 2)` | `NOT NULL` | Exact `Decimal` |
| `currency` | `CHAR(3)` | `NOT NULL` | ISO 4217 (e.g. `USD`, `EUR`) |
| `last_event_ts` | `TIMESTAMPTZ` | `NOT NULL` | Monotonic guard |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

* **Unique Constraint:** `uq_reservations_tenant_external_ref` on `(tenant_id, external_ref)`

### 1.4 `cleaning_tasks` (Slice 2)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | |
| `property_id` | `UUID` | `FK -> properties.id`, `NOT NULL` | |
| `reservation_id` | `UUID` | `FK -> reservations.id`, `NULL` | Nullable for standalone `ledger.*` events (ADR-005) |
| `ledger_external_ref` | `VARCHAR(128)` | `NULL`, indexed | Upstream ledger/payout ref for `ledger.*` ordering |
| `scheduled_start_utc` | `TIMESTAMPTZ` | `NOT NULL` | Derived from `checkout_utc` + `default_checkout_hour` |
| `property_local_time` | `VARCHAR(64)` | `NOT NULL` | ISO local time in `Property.timezone` |
| `status` | `VARCHAR(32)` | `NOT NULL` | `scheduled` \| `rescheduled` \| `in_progress` \| `completed` \| `cancelled` |
| `notes` | `TEXT` | `NULL` | |

### 1.5 `ledger_entries` (Slice 2)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | |
| `reservation_id` | `UUID` | `FK -> reservations.id`, `NULL` | Nullable for standalone `ledger.*` events (ADR-005) |
| `ledger_external_ref` | `VARCHAR(128)` | `NULL`, indexed | Upstream ledger/payout ref for `ledger.*` ordering |
| `entry_type` | `VARCHAR(32)` | `NOT NULL` | `booking_charge` \| `modification_delta` \| `refund` \| `payout` |
| `expected_amount` | `NUMERIC(12, 2)` | `NOT NULL` | |
| `recorded_amount` | `NUMERIC(12, 2)` | `NOT NULL` | |
| `currency` | `CHAR(3)` | `NOT NULL` | |
| `reconciliation_status` | `VARCHAR(32)` | `NOT NULL` | `matched` \| `discrepancy_flagged` |
| `last_event_ts` | `TIMESTAMPTZ` | `NULL` | Monotonic ordering guard for `ledger.*` events (`(tenant_id, ledger_external_ref)`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

### 1.6 `conflict_review_items` (Slice 2 insert-only; Slice 3 API & UI)
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | |
| `tenant_id` | `VARCHAR(64)` | `NOT NULL`, indexed | |
| `property_id` | `UUID` | `FK -> properties.id`, `NOT NULL` | |
| `reservation_id` | `UUID` | `FK -> reservations.id`, `NULL` | |
| `webhook_event_id` | `UUID` | `FK -> webhook_events.id`, `NOT NULL` | |
| `conflict_type` | `VARCHAR(64)` | `NOT NULL` | `out_of_order_event` \| `post_cleaning_modification` \| `ledger_discrepancy` |
| `urgency` | `VARCHAR(16)` | `NOT NULL` | `low` \| `medium` \| `high` |
| `suggested_action` | `TEXT` | `NOT NULL` | |
| `status` | `VARCHAR(32)` | `NOT NULL` | `open` \| `approved` \| `resolved` |
| `resolved_by` | `VARCHAR(128)` | `NULL` | Operator identifier |
| `resolution_notes` | `TEXT` | `NULL` | Operator resolution notes |
| `resolved_at` | `TIMESTAMPTZ` | `NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

---

## 2. State Transition Rules

### 2.1 Ingestion & Ordering Guard
1. Verify `Property` exists for `(tenant_id, property_external_ref)`. If not, return `404 Not Found`.
2. Attempt `INSERT` into `webhook_events`. On `UniqueViolation` for `(tenant_id, source, event_id)`, return `200 OK` with `status = "duplicate_ignored"` and perform **zero** mutations.
3. Lock `Reservation` with `SELECT ... FOR UPDATE` (using `INSERT ... ON CONFLICT DO NOTHING` first if creating).
4. If `sequence_ts < reservation.last_event_ts`:
   * Update `webhook_events.status = "out_of_order_flagged"`.
   * Create `ConflictReviewItem` (`conflict_type = "out_of_order_event"`).
   * Do **not** mutate `Reservation`, `CleaningTask`, or `LedgerEntry`.

### 2.2 Cleaning Handoff Transitions
| Event Type | Current `CleaningTask.status` | Action |
| :--- | :--- | :--- |
| `reservation.confirmed` | *(none)* | Create `CleaningTask` (`status = "scheduled"`) using `checkout_utc` directly when provided, or `default_checkout_hour` in `Property.timezone` if `checkout_utc` has no time component. |
| `reservation.extended` / `modified` | `scheduled` or `rescheduled` | Update `scheduled_start_utc` & `property_local_time`, set `status = "rescheduled"`. |
| `reservation.extended` / `modified` | `in_progress` or `completed` | Leave untouched; open `ConflictReviewItem` (`post_cleaning_modification`). |
| `reservation.cancelled` | `scheduled` or `rescheduled` | Set `status = "cancelled"`. |
| `reservation.cancelled` | `in_progress` or `completed` | Preserve status; open `ConflictReviewItem` (`post_cleaning_modification`). |

### 2.3 Ledger Reconciliation Transitions (Slice 2)
* **Exact Comparison:** Compare `expected_amount` and `recorded_amount` using Python `Decimal` / PostgreSQL `NUMERIC(12, 2)`, and verify `event.currency == reservation.currency`. On `reservation.confirmed`, `recorded_amount` defaults to `0.00` if omitted from payload.
* **Matched:** If `expected_amount == recorded_amount` and currencies match $\rightarrow$ set `LedgerEntry.reconciliation_status = "matched"`.
* **Discrepancy:** If `expected_amount != recorded_amount` or currencies mismatch $\rightarrow$ set `LedgerEntry.reconciliation_status = "discrepancy_flagged"` and open a `ConflictReviewItem` (`conflict_type = "ledger_discrepancy"`).
* **Event Mapping:** `reservation.confirmed` $\rightarrow$ `booking_charge`; `reservation.extended` / `modified` $\rightarrow$ `modification_delta`; `reservation.cancelled` $\rightarrow$ `refund` / `payout`; `ledger.*` $\rightarrow$ standalone or reservation-linked entries serialized via `pg_advisory_xact_lock` on `(tenant_id, ledger_external_ref)`.

---

## 3. API Contracts

### 3.1 `POST /api/v1/events` (Slice 1)
**Request Body:**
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
**Response (`200 OK`):**
```json
{
  "event_id": "evt_001",
  "status": "processed",
  "conflict_created": false
}
```

### 3.2 Read & Resolution Endpoints
* `GET /health` → `200 OK` (`{"status": "ok"}`)
* `GET /api/v1/events?tenant_id=...` → List `WebhookEvent` audit log (Slice 1)
* `GET /api/v1/reservations?tenant_id=...` → List reconciled `Reservation`s (Slice 2)
* `GET /api/v1/cleaning-tasks?tenant_id=...` → List `CleaningTask`s (Slice 2)
* `GET /api/v1/ledger-entries?tenant_id=...` → List `LedgerEntry`s (Slice 2)
* `GET /api/v1/conflicts?tenant_id=...&status=open` → List `ConflictReviewItem`s (Slice 3)
* `POST /api/v1/conflicts/{id}/resolve` → Approve/resolve a conflict with `resolved_by` and `resolution_notes` (Slice 3)

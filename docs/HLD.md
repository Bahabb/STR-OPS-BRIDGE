# High-Level Design (HLD): `str-ops-bridge`

> **Living Document:** This document defines the system architecture, component boundaries, data flows, and non-negotiable invariants for `str-ops-bridge`.

---

## 1. System Overview & Sidecar Positioning

`str-ops-bridge` is an **open-source, self-hosted sidecar reconciliation layer** for in-development short-term rental (STR) platforms. It sits beside a host platform over HTTP/JSON boundaries, absorbs messy external/internal events, enforces cross-domain invariants across bookings, cleanings, and ledger entries, and routes ambiguous anomalies to a human-in-the-loop conflict review queue.

```text
+-------------------------------------------------------------------+
|               HOST STR PLATFORM (In-Development)                  |
|  [Booking Service]      [Cleaning Dispatch]     [Billing/Ledger]  |
+---------+------------------------^----------------------^---------+
          | (1) Native events/     | (3) Reconciled state |
          |     webhooks           |     & conflict alerts|
          v                        |                      |
+-------------------------------------------------------------------+
|                THIN ADAPTER LAYER (adapters/)                     |
|  - Translates host payloads -> Canonical Event Envelope           |
|  - Maps host property/booking IDs <-> external_ref                |
+---------------------------------+---------------------------------+
                                  | (2) POST /api/v1/events
                                  v
+-------------------------------------------------------------------+
|                     str-ops-bridge (Sidecar)                      |
|                                                                   |
|  +-----------------------+     +-------------------------------+  |
|  |   Ingestion Guard     |---->|   Atomic State Reconciler     |  |
|  | - Tenant/Property chk |     | - SELECT ... FOR UPDATE       |  |
|  | - Idempotency key     |     | - Reservation <-> Cleaning    |  |
|  | - sequence_ts check   |     |   <-> LedgerEntry transitions |  |
|  +-----------+-----------+     +---------------+---------------+  |
|              |                                 |                  |
|              v                                 v                  |
|  +-------------------------------------------------------------+  |
|  |              Conflict Review Queue (HITL)                   |  |
|  |  - Out-of-order events, post-cleaning cancellations,        |  |
|  |    ledger discrepancies -> explicit operator resolution     |  |
|  +-------------------------------------------------------------+  |
|                                |                                  |
|                                v                                  |
|  +-------------------------------------------------------------+  |
|  |          PostgreSQL 16 (Multi-Tenant, ACID, NUMERIC)        |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
                                  ^
                                  | (4) Operator Console (React + TS)
                                  v
                          [Human Operator]
```

---

## 2. Core Architectural Components

1. **Thin Adapter Layer (`adapters/`):**
   * Host-specific translators implementing `BaseEventAdapter` that convert native webhooks into the canonical `POST /api/v1/events` envelope.
   * Keeps vendor-specific parsing out of core domain models.
2. **Ingestion Guard (`app/services/ingestion.py`):**
   * Validates `tenant_id` and `property_id` existence (rejects unknown properties rather than creating stubs).
   * Enforces composite idempotency on `(tenant_id, source, event_id)`.
   * Persists every incoming event in `WebhookEvent` as an immutable audit log.
3. **Atomic State Reconciler (`app/services/reconciler.py`):**
   * Executes within a single PostgreSQL transaction.
   * Uses `INSERT ... ON CONFLICT DO NOTHING` + `SELECT ... FOR UPDATE` on `Reservation` to serialize concurrent updates for the same `(tenant_id, external_ref)`.
   * Checks monotonic ordering (`sequence_ts >= reservation.last_event_ts`).
   * Applies deterministic transitions to `Reservation`, checkout-anchored `CleaningTask` (using `Property.timezone` IANA + `default_checkout_hour`), and `LedgerEntry` (`Decimal` / `NUMERIC(12, 2)`).
4. **Human-in-the-Loop Conflict Queue (`app/services/conflicts.py`):**
   * Captures non-deterministic or protected-state anomalies in `ConflictReviewItem` (`out_of_order_event`, `post_cleaning_modification`, `ledger_discrepancy`).
   * Requires explicit operator approval via `POST /api/v1/conflicts/{id}/resolve` before mutating protected state.
5. **Operator Console (`frontend/`):**
   * React 18+ / TypeScript / Tailwind UI scoped by `TenantSelector`, providing event simulation, reservation/cleaning/ledger inspection, and conflict resolution.

---

## 3. Non-Negotiable Domain Invariants

1. **Strict Multi-Tenancy:** Every table, foreign key, unique constraint, query, and API call is scoped by `tenant_id`.
2. **Idempotent Ingestion:** Re-sending `(tenant_id, source, event_id)` returns HTTP `200` with `status = "duplicate_ignored"` and performs zero state mutations.
3. **Monotonic Ordering:** If `sequence_ts < reservation.last_event_ts`, never regress newer state; persist `WebhookEvent` as `out_of_order_flagged` and open a `ConflictReviewItem`.
4. **Checkout-Anchored Cleaning Handoffs:** `CleaningTask` timestamps are derived from `Reservation.checkout_utc` + `Property.default_checkout_hour` in `Property.timezone` (IANA). `in_progress` or `completed` tasks are never silently overwritten.
5. **Exact Time & Money:** `Decimal` + `NUMERIC(12, 2)` only (never `float`); `TIMESTAMPTZ` (UTC) paired with IANA timezone strings.
6. **Human-in-the-Loop Boundary:** Ambiguous conflicts remain open in `ConflictReviewItem` until an operator explicitly resolves them.

---

## 4. Tech Stack & Deployment

* **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`asyncpg`), Alembic, PostgreSQL 16.
* **Frontend:** React 18+, TypeScript (strict mode), Vite, Tailwind CSS.
* **Local & CI:** Docker Compose (`postgres`, `backend`, `frontend`) and GitHub Actions (`.github/workflows/ci.yml`).

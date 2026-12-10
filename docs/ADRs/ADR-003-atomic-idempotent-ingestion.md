# ADR-003: Atomic Idempotent Event Ingestion & Strict Boundary Validation

- **Status:** Accepted
- **Date:** 2026-12-10
- **Context:** Story 1.2 (`POST /api/v1/events`)

## Decision

1. **Atomic Idempotency via PostgreSQL `ON CONFLICT DO NOTHING`:**
   - Instead of a check-then-insert (`SELECT` followed by `INSERT`), `ingest_event` executes:
     `INSERT INTO webhook_events ... ON CONFLICT (tenant_id, source, event_id) DO NOTHING RETURNING id`.
   - If `RETURNING id` yields `None`, the event is a duplicate and returns `200 OK` with `status = "duplicate_ignored"` and zero state mutations.
2. **Minimal `duplicate_ignored` Response:**
   - Because `POST /api/v1/events` is an ingestion command (not a `GET` query), duplicate responses return `{status, event_id, tenant_id}` without an extra `SELECT` round-trip.
3. **Strict Boundary Validation (Pydantic v2):**
   - `sequence_ts` uses `AwareDatetime` to reject naive timestamps without a timezone offset (`422`).
   - Monetary fields use `StrictDecimal` (a `BeforeValidator` rejecting `float` inputs) so hosts must send decimal strings or integers, preventing IEEE-754 binary rounding drift.

## Consequences

- Concurrent duplicate webhook retries are race-free without application-level distributed locks.
- Hosts sending `float` money or naive timestamps fail fast at the HTTP boundary with `422 Unprocessable Entity`.

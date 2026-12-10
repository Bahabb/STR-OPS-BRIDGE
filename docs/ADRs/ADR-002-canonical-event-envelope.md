# ADR-002: Sidecar Canonical Event Envelope Design

- **Status:** Accepted
- **Date:** 2026-12-09
- **Context:** `str-ops-bridge` (Sidecar Integration Architecture)

---

## Context

`str-ops-bridge` is designed as an open-source, self-hosted sidecar reconciliation layer for in-development STR platforms. Different host platforms and OTAs emit incompatible webhook schemas, proprietary field names, and vendor-specific identifiers.

Coupling core reconciliation logic to any single vendor's payload format would pollute domain models and make the sidecar difficult to adopt.

## Decision

`str-ops-bridge` exposes **one canonical ingestion endpoint** (`POST /api/v1/events`) accepting a standardized JSON envelope:

- `tenant_id` (`string`) — Strict multi-tenant isolation key.
- `source` (`string`) — Upstream adapter/system identifier.
- `event_id` (`string`) — Upstream idempotency key (`(tenant_id, source, event_id)` is unique).
- `sequence_ts` (`TIMESTAMPTZ` / ISO-8601 UTC) — Monotonic ordering timestamp.
- `event_type` (`string`) — Canonical domain event name (e.g., `reservation.confirmed`, `reservation.extended`, `reservation.cancelled`).
- `payload` (`object`) — Domain fields using `external_ref` mappings (`property_external_ref`, `reservation_external_ref`) and decimal strings for money.

All vendor-specific parsing and ID mapping lives outside the core engine in thin, swappable adapters (`adapters/`).

## Consequences

- **Pros:**
  - Core domain models, idempotency, and state reconciliation remain 100% vendor-agnostic.
  - Host platforms can integrate by implementing a lightweight `BaseEventAdapter` without touching `str-ops-bridge` internals.
  - Internal `UUID` primary keys remain decoupled from host platform IDs via `external_ref`.
- **Cons:**
  - Host platforms (or their adapters) must translate native webhooks into the canonical envelope before calling `POST /api/v1/events`.

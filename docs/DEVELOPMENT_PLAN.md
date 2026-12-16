# Development & Integration Plan: `str-ops-bridge`

## 1. Vision & Core Goal
`str-ops-bridge` is an **open-source, self-hosted sidecar reconciliation layer** built for **in-development short-term rental (STR) platforms**.

When building an STR platform from scratch, teams often implement booking tables, cleaning schedules, and payment records independently—only to discover in production that webhook retries, out-of-order OTA updates, stay extensions, late cancellations, and timezone/rounding bugs cause silent state drift across those domains. `str-ops-bridge` solves this by sitting beside the host platform over clean HTTP/JSON contracts, absorbing messy external events, enforcing strict invariants, and exposing reconciled state and human-in-the-loop conflict workflows.

---

## 2. Explicit Scope Boundaries

### 2.1 In Scope
* **Canonical Event Ingestion API (`POST /api/v1/events`):**
  * Versioned, schema-validated JSON ingestion endpoint accepting `tenant_id`, `source`, `event_id`, `sequence_ts`, `event_type`, and domain payload.
  * Persistent `WebhookEvent` audit log with strict idempotency on `(tenant_id, source, event_id)` (`duplicate_ignored`) and monotonic timestamp checks (`out_of_order_flagged`).
* **Cross-Domain State Reconciliation Engine:**
  * Atomic PostgreSQL transactions keeping `Reservation`, checkout-anchored `CleaningTask`, and `LedgerEntry` aligned across `confirmed`, `modified`/`extended`, `checked_in`, `checked_out`, and `cancelled` transitions.
  * Timezone-safe checkout calculation storing UTC alongside property IANA timezones (`Africa/Algiers`, `Europe/Paris`, etc.) and exact `Decimal` / `NUMERIC(12, 2)` financial math.
* **Human-in-the-Loop Conflict & Exception Queue:**
  * Automatic flagging of anomalies (out-of-order events, cancellations arriving after `in_progress`/`completed` cleanings, ledger discrepancies) into `ConflictReviewItem`.
  * Controlled operator approval/resolution endpoints with audit trails—never silent destructive overrides.
* **Sidecar Integration Kit (Adapters, SDK/Contracts & Replay Tools):**
  * OpenAPI 3.1 specification, JSON Schema contracts, and a reference **Adapter Interface** showing how an upstream platform translates its native webhooks/models into `str-ops-bridge` canonical events.
  * Outbound webhook notifications / polling endpoints so the host platform can consume reconciled state and conflict alerts.
  * Deterministic CLI/script event-replay and chaos simulator (duplicate bursts, out-of-order sequences, DST boundary shifts) for host-platform testing.
* **Multi-Tenant Isolation & Operator Console:**
  * Strict `tenant_id` scoping across every database table, query, and API boundary.
  * Lean React + TypeScript operator UI for inspecting reservations, cleaning schedules, ledger discrepancies, and resolving flagged conflicts.
* **Production-Grade Open-Source Packaging:**
  * One-command `docker-compose up` setup, Alembic migrations, Pytest integration test suite against real PostgreSQL 16, GitHub Actions CI, and `docs/` (`HLD.md`, `LLD.md`, `INTEGRATION.md`, `ADRs/`).

### 2.2 Out of Scope
* **Guest, Cleaner, or Maintenance Messaging:** No WhatsApp, SMS, Twilio, OTA chat, unified inbox, or LLM message drafting.
* **Full Channel Manager / Two-Way OTA Sync:** No listing distribution, rate pushing, or availability calendar sync to Airbnb, Booking.com, or Vrbo.
* **Payment Gateway / Full Accounting System:** No executing live Stripe charges/payouts, bank feed reconciliation, or double-entry general ledger tax accounting.
* **Proprietary Platform Plugins:** No private API hooks or closed-source adapters tied to proprietary SaaS platforms (e.g., Base360.ai).
* **Authentication / IAM Provider Replacement:** The sidecar will enforce `tenant_id` isolation and support API key / header-based service authentication at the boundary, rather than building a full user-signup/OAuth identity provider.

---

## 3. How `str-ops-bridge` Integrates & Can Be Built Upon

To make `str-ops-bridge` genuinely adoptable by an in-development STR platform without coupling to its internal codebase, integration happens across **four clean seams**:

```text
+-------------------------------------------------------------------+
|               HOST STR PLATFORM (In-Development)                  |
|  [Booking Service]      [Cleaning Dispatch]     [Billing/Ledger]  |
+---------+------------------------^----------------------^---------+
          | (1) Native events/     | (3) Reconciled state |
          |     webhooks           |     & conflict alerts|
          v                        |                      |
+-------------------------------------------------------------------+
|                THIN ADAPTER LAYER (Host-Owned / Plug-in)          |
|  - Translates host payloads -> Canonical Event Envelope           |
|  - Maps host property/booking IDs <-> external_ref                |
+---------------------------------+---------------------------------+
                                  | (2) POST /api/v1/events
                                  v
+-------------------------------------------------------------------+
|                     str-ops-bridge (Sidecar)                      |
|  - Ingestion Guard (Idempotency + sequence_ts Ordering)           |
|  - Atomic Reconciler (Reservation <-> CleaningTask <-> Ledger)    |
|  - Conflict Review Queue + Operator UI (React + TS)               |
+-------------------------------------------------------------------+
```

### 3.1 Integration Patterns for Host Platforms
1. **Inbound Event Ingestion (Push via HTTP/JSON):**
   * The host platform (or a thin adapter function) forwards booking and payment events to `POST /api/v1/events` using the canonical envelope (`tenant_id`, `source`, `event_id`, `sequence_ts`, `event_type`, `payload`).
   * Because ingestion is idempotent, the host platform can safely retry failed HTTP calls without duplicating cleanings or ledger entries.
2. **Outbound State Consumption (Pull APIs & Outbound Webhooks):**
   * **Read APIs:** The host platform queries `GET /api/v1/reservations/{external_ref}`, `GET /api/v1/cleaning-tasks`, and `GET /api/v1/ledger-entries` to display reconciled state or verify consistency.
   * **Outbound Callback Hook (Optional Webhook):** When state transitions or a `ConflictReviewItem` is opened/resolved, `str-ops-bridge` can emit a signed JSON webhook to a configured host callback URL.
3. **Human-in-the-Loop Operator UI (Embedded or Standalone):**
   * Early-stage teams without an internal ops dashboard can use `str-ops-bridge`'s React + TypeScript UI directly to triage flagged conflicts, or build their own UI against the REST API.
4. **Extensibility Points for Open-Source Contributors:**
   * **Custom Source Adapters (`adapters/`):** A Python protocol/base class (`BaseEventAdapter`) with reference examples (e.g., generic OTA webhook adapter, Stripe-style payout adapter) so contributors can add new source formats without touching core reconciliation logic.
   * **Pluggable Reconciliation Rules:** Clear separation between ingestion transport, state-machine transition rules, and persistence repositories so new event types (e.g., `reservation.checked_in`, `maintenance.hold`) can be added cleanly with unit/integration tests.

---

## 4. Development Roadmap & Engineering Workflow

To guarantee the sidecar goal is met without over-engineering or scope creep, development follows **four vertical slices** with strict quality gates at each stage.

### Phase 0: Foundation, Contracts & Repo Hygiene
* **Deliverables:**
  * Repository structure (`backend/`, `frontend/`, `adapters/`, `scripts/`, `docs/`, `ADRs/`).
  * `docker-compose.yml` running PostgreSQL 16, FastAPI, and React dev server.
  * Finalized `docs/HLD.md` and `docs/INTEGRATION.md` defining the canonical event JSON contract before writing domain code.
* **Exit Gate:** `docker-compose up` boots cleanly; `/health` responds; Alembic runs an initial migration against PostgreSQL 16.

### Phase 1 (Vertical Slice 1): Ingestion Guard, Multi-Tenancy & Idempotency
* **Deliverables:**
  * SQLAlchemy models & Alembic migrations for `Property` and `WebhookEvent` with composite uniqueness on `(tenant_id, source, event_id)`.
  * `POST /api/v1/events` endpoint validating Pydantic v2 schemas, enforcing `tenant_id` isolation, ignoring duplicates (`duplicate_ignored`), and flagging out-of-order timestamps (`out_of_order_flagged`).
* **Exit Gate:** Pytest integration tests prove zero duplicate side effects under concurrent retries, strict tenant isolation, and accurate out-of-order detection.

### Phase 2 (Vertical Slice 2): Cross-Domain State & Handoff Reconciler
* **Deliverables:**
  * `Reservation`, `CleaningTask`, and `LedgerEntry` models using `NUMERIC(12, 2)` and UTC + IANA timezone fields.
  * Single-transaction reconciliation service handling `reservation.confirmed`, `reservation.extended` / `modified`, `reservation.cancelled`, and payment/payout events (`booking_charge`, `modification_delta`, `refund`, `payout`).
  * Monotonic ordering guard (`sequence_ts < last_event_ts`) for `ledger.*` events scoped to `(tenant_id, ledger_external_ref)` (per ADR-005).
  * Row-level locking (`SELECT ... FOR UPDATE`) on `Reservation` to prevent concurrent event race conditions.
* **Exit Gate:** Pytest suite verifies checkout-anchored cleaning shifts across DST/IANA timezones, exact `Decimal` ledger discrepancy detection, and protection of `completed` cleaning tasks on late cancellations.

### Phase 3 (Vertical Slice 3): Conflict Review Queue & Operator UI
* **Deliverables:**
  * `ConflictReviewItem` persistence and API endpoints (`GET /api/v1/conflicts`, `POST /api/v1/conflicts/{id}/resolve`) with explicit audit logging.
  * React + TypeScript operator console displaying reconciled reservations, checkout-anchored cleaning schedules, ledger discrepancies, and one-click conflict approval workflows.
* **Exit Gate:** End-to-end test demonstrating an out-of-order or post-cleaning cancellation event landing in the conflict queue and resolving safely only after operator approval.

### Phase 4 (Vertical Slice 4): Sidecar Integration Kit, Simulator & CI Hardening
* **Deliverables:**
  * Reference `BaseEventAdapter` + sample host-platform adapter (`adapters/sample_pms_adapter.py`).
  * Event replay & chaos CLI (`scripts/replay_events.py`) that fires realistic scenarios (extensions, retries, out-of-order bursts, ledger mismatches) against a running instance.
  * GitHub Actions CI pipeline running ruff/mypy, Pytest (against PostgreSQL service container), frontend build/type-check, and OpenAPI spec export validation.
* **Exit Gate:** A third-party developer can clone the repo, run `docker-compose up`, execute the replay script, and inspect reconciled state and conflicts in the UI in under 5 minutes.

---

## 5. Engineering Practices to Assure Quality
* **Invariants First:** Every PR and test case maps directly back to the core invariants (`tenant_id` isolation, idempotency, monotonic ordering, `Decimal` money, UTC + IANA timezones, and human-in-the-loop conflict resolution).
* **Test Against Real PostgreSQL:** Never mock SQL constraints or transaction isolation—run integration tests against PostgreSQL 16 so unique constraints, `NUMERIC` precision, and row locks are verified for real.
* **ADRs for Key Decisions:** Document non-obvious choices in `docs/ADRs/` (e.g., *ADR-001: Flagging Out-of-Order Events vs. Delay-Buffer Queues*, *ADR-002: Sidecar Canonical Event Envelope Design*).


---

## CI / Workflow Improvements (Future)

* **Dependency Caching:** Add `cache: "pip"` to `actions/setup-python@v5` and `cache: "npm"` to `actions/setup-node@v4` in `.github/workflows/ci.yml` to avoid re-downloading packages on every run.
* **Path Filters (Optional):** Add `paths` filters so `backend` and `frontend` jobs only run when their respective directories change if CI duration grows.

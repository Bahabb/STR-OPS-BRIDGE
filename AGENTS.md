# AGENTS.md — Engineering & Collaboration Guide for `str-ops-bridge`

> **For the Coding Agent:** Read this entire file before proposing plans, creating files, or editing code. This file is the single source of truth for architecture, invariants, workflow modes, testing, and documentation standards in `str-ops-bridge`.

---

## 1. Project Identity & Mission

* **Project:** `str-ops-bridge`
* **What It Is:** An **open-source, self-hosted sidecar reconciliation layer** for **in-development short-term rental (STR) platforms**.
* **Core Problem Solved:** Early-stage STR platforms build booking CRUD, turnover cleaning dispatch, and financial ledgers separately—leading to split-brain state when webhooks retry, arrive out of order, extend/cancel stays across timezones, or drift in currency math. `str-ops-bridge` sits beside the host platform over clean HTTP/JSON boundaries, enforces strict invariants, and routes ambiguous anomalies to a human-in-the-loop conflict review queue.
* **Integration Architecture (Option A — Canonical Contract + Thin Adapters):**
  * `str-ops-bridge` exposes **one canonical ingestion API** (`POST /api/v1/events`) accepting a standard JSON envelope (`tenant_id`, `source`, `event_id`, `sequence_ts`, `event_type`, `payload`).
  * External/host-specific webhook formats are translated outside the core engine using **thin, swappable adapter modules** (`adapters/`). Never pollute core domain models with vendor-specific parsing logic.
* **Explicitly Out of Scope (NEVER Implement):**
  * Guest, cleaner, or maintenance messaging / SMS / WhatsApp / chat inbox / LLM message drafting.
  * Two-way OTA channel manager (listing/rate/availability sync to Airbnb, Booking.com, Vrbo).
  * Live payment execution (Stripe charges/payouts) or full double-entry tax accounting.
  * Proprietary SaaS hooks or claims of integration with closed platforms (e.g., Base360.ai).

---

## 2. Tech Stack & Repository Layout

* **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`asyncpg`), Alembic, PostgreSQL 16.
* **Frontend:** React 18+, TypeScript (strict mode), Vite, Tailwind CSS.
* **Testing & Quality:** Pytest (`pytest-asyncio`, `httpx`), Vitest + React Testing Library, `ruff` (linter/formatter), `mypy` (type-checking).
* **Infrastructure & CI:** Docker Compose (`postgres`, `backend`, `frontend`), GitHub Actions (`.github/workflows/ci.yml`).

### Target Directory Structure
```text
str-ops-bridge/
├── AGENTS.md                  # This file (agent operating rules)
├── README.md                  # Quickstart, architecture summary & sidecar integration guide
├── docker-compose.yml         # Local production-parity stack (Postgres 16, API, UI)
├── .github/workflows/ci.yml   # Automated lint, type-check, migration & test pipeline
├── backend/
│   ├── alembic/               # Database migrations
│   ├── app/
│   │   ├── api/v1/            # FastAPI routers (events, reservations, cleanings, ledger, conflicts)
│   │   ├── core/              # Config, DB session, tenant context, decimal/timezone helpers
│   │   ├── models/            # SQLAlchemy ORM models
│   │   ├── schemas/           # Pydantic v2 request/response contracts
│   │   ├── services/          # Ingestion guard, state reconciler, conflict queue logic
│   │   └── main.py
│   └── tests/
│       ├── unit/              # Pure domain, timezone, Decimal, and state-machine tests
│       └── integration/       # Real PostgreSQL 16 constraint, locking & API tests
├── frontend/
│   └── src/
│       ├── api/               # Typed REST client matching backend OpenAPI schemas
│       ├── components/        # Slice-specific UI components
│       └── pages/             # Operator console views
├── adapters/                  # Thin reference adapters translating host events -> canonical envelope
├── scripts/                   # Deterministic event replay & chaos simulator CLI
└── docs/
    ├── PROJECT_CONTEXT.md     # Background, vision & strategic positioning
    ├── DEVELOPMENT_PLAN.md    # Scope boundaries, integration seams & vertical roadmap
    ├── HLD.md                 # High-Level Design (living document)
    ├── LLD.md                 # Low-Level Design (schemas, endpoints, state tables)
    ├── INTEGRATION.md         # Sidecar contract & adapter authoring guide
    └── ADRs/                  # Architecture Decision Records (ADR-001, ADR-002, ...)
```

---

## 3. Non-Negotiable Domain Invariants

Every line of backend, frontend, and test code MUST uphold these six invariants:

1. **Strict Multi-Tenancy (`tenant_id`):**
   * Every table, foreign key, unique constraint, query, and API call is scoped by `tenant_id`. Cross-tenant reads or writes are critical security bugs.
2. **Idempotent Ingestion:**
   * `WebhookEvent` enforces a composite unique constraint on `(tenant_id, source, event_id)`. Re-sending an existing event returns HTTP `200` with `status = "duplicate_ignored"` and performs **zero** state mutations.
3. **Monotonic Ordering & Conflict Flagging:**
   * Each `Reservation` tracks `last_event_ts`. If an incoming event has `sequence_ts < reservation.last_event_ts`, **never regress newer state**. Persist the `WebhookEvent` as `out_of_order_flagged` and open a `ConflictReviewItem`.
4. **Checkout-Anchored Cleaning Handoffs:**
   * `CleaningTask` is anchored to `Reservation.checkout_utc` + property `default_checkout_hour` in `Property.timezone` (IANA).
   * `reservation.extended` / `modified` $\rightarrow$ moves `scheduled` or `rescheduled` tasks to the new checkout timestamp (`status = "rescheduled"`). If `in_progress` or `completed`, leave untouched and create a `ConflictReviewItem`.
   * `reservation.cancelled` $\rightarrow$ cancels `scheduled` or `rescheduled` tasks (`status = "cancelled"`). If `in_progress` or `completed`, preserve task status and create a `ConflictReviewItem`.
5. **Exact Time & Money Representation:**
   * **Money:** Use Python `Decimal` and PostgreSQL `NUMERIC(12, 2)` only. **Never** use `float` or `DOUBLE PRECISION`.
   * **Time:** Store timezone-aware UTC timestamps (`TIMESTAMPTZ`) paired with the property's IANA timezone string (e.g., `"Africa/Algiers"`, `"Europe/Paris"`).
6. **Human-in-the-Loop Override Boundary:**
   * Automated reconciliation only executes deterministic, invariant-safe transitions. Ambiguous conflicts (out-of-order events, late post-cleaning cancellations, ledger discrepancies) remain open in `ConflictReviewItem` until an operator explicitly approves a resolution via the API/UI.

---

## 4. Collaboration Modes (Per-Task Switch)

The developer chooses the working mode **for each task**:

* **Mode A — Mentorship / Pairing Mode (Default if user asks to discuss/learn):**
  1. Do **not** dump full implementation code immediately.
  2. Present the trade-offs, edge cases, and failure modes for the current step (e.g., race conditions, DST boundaries, DB locks, missing `tenant_id`).
  3. Ask 1–2 pointed "what if" questions so the developer validates their mental model first.
  4. Once the developer confirms or answers, proceed with TDD implementation.
* **Mode B — Direct Execution Mode (When user says "build it", "direct mode", or approves a plan):**
  1. Output a concise 4–6 bullet implementation plan (files to touch, tests to write first, UI component included).
  2. Follow the TDD & Vertical Slice workflow below immediately without unnecessary back-and-forth.

> **Rule:** At the start of any new task, if the user has not explicitly stated Mode A or Mode B, ask: *"Would you like **Mode A (Mentorship/Pairing)** or **Mode B (Direct Execution)** for this task?"* before writing code.

---

## 5. Mandatory Engineering Workflow (TDD + Full-Stack Slices + Docs + CI)

Every feature or slice MUST follow this exact sequence:

### Step 1: Architecture & Design Alignment (`HLD.md`, `LLD.md`, `ADRs/`)
* Before writing code for a slice, ensure `docs/LLD.md` reflects the exact database columns, constraints, state transition rules, and API request/response JSON schemas for that slice.
* If a non-obvious architectural trade-off is made (e.g., pessimistic row locking vs. optimistic locking, flagging out-of-order events vs. buffering), create or update a concise ADR in `docs/ADRs/ADR-XXX-title.md`.

### Step 2: Test-Driven Development (Red $\rightarrow$ Green $\rightarrow$ Refactor)
* **Write tests FIRST** before implementing production logic:
  * **Backend:** Write failing Pytest unit tests (`backend/tests/unit/`) and integration tests (`backend/tests/integration/`) running against **real PostgreSQL 16** (never mock SQL unique constraints, `NUMERIC` precision, or transactions).
  * **Frontend:** Write failing Vitest component tests (`frontend/src/**/*.test.tsx`) verifying rendered state, error handling, and user actions.
* Run the test suite to confirm tests fail for the expected reason (**Red**).
* Implement the minimal, clean code to make all tests pass (**Green**), then refactor for clarity (**Refactor**).

### Step 3: Full-Stack Vertical Slices (Backend + Specific UI Components)
Never build backend-only slices without their corresponding operator UI components. Every slice must deliver an end-to-end usable flow:

* **Slice 1 — Ingestion Guard, Multi-Tenancy & Event Audit:**
  * *Backend:* `Property` & `WebhookEvent` models/migrations, `POST /api/v1/events`, composite idempotency `(tenant_id, source, event_id)`, monotonic `sequence_ts` check, `GET /api/v1/events`.
  * *UI Components:* `TenantSelector` header control, `EventSimulatorForm` (to send/replay test JSON events), and `WebhookEventLogTable` (displaying `processed`, `duplicate_ignored`, and `out_of_order_flagged` badges).
* **Slice 2 — Cross-Domain State & Handoff Reconciler:**
  * *Backend:* `Reservation`, `CleaningTask`, and `LedgerEntry` models/migrations, atomic reconciliation service (`SELECT ... FOR UPDATE`), IANA timezone checkout calculator, `Decimal` ledger discrepancy checker, and read endpoints.
  * *UI Components:* `ReservationReconciliationList`, `CleaningScheduleBoard` (showing UTC + property local time and `rescheduled`/`cancelled` transitions), and `LedgerReconciliationTable` (highlighting `matched` vs. `discrepancy_flagged` rows).
* **Slice 3 — Human-in-the-Loop Conflict Queue:**
  * *Backend:* `ConflictReviewItem` model/migration, automatic conflict creation on anomalies, `GET /api/v1/conflicts`, and audited `POST /api/v1/conflicts/{id}/resolve`.
  * *UI Components:* `ConflictQueuePanel` (filterable by urgency/type) and `ConflictResolutionModal` (inspecting payload + current state side-by-side with explicit operator approve/override actions).
* **Slice 4 — Sidecar Integration Kit & Replay Simulator:**
  * *Backend/Tools:* `adapters/base.py` (`BaseEventAdapter`), `adapters/sample_pms_adapter.py`, `scripts/replay_events.py`, and `docs/INTEGRATION.md`.
  * *UI Components:* `AdapterPreviewDrawer` / live replay status indicator showing external host payloads mapped into canonical events.

### Step 4: Documentation & CI Definition of Done
A task is **NOT complete** until all checks below pass:
1. `pytest` passes (unit + real PostgreSQL 16 integration tests).
2. `ruff check .` and `mypy app` pass with zero errors.
3. Frontend `npm run typecheck`, `npm run lint`, and `npm test` (Vitest) pass.
4. `docs/LLD.md` (and `docs/HLD.md` if high-level architecture changed) matches the implemented code.
5. `README.md` is updated whenever setup commands, endpoints, or slice capabilities change.
6. `.github/workflows/ci.yml` executes the exact same checks run locally.

---

## 6. Quick Reference: How You (the Developer) Should Prompt This Agent

Copy and adapt these prompts when working with your agent:

* **Starting a new slice in Mentorship Mode:**
  > *"Read `AGENTS.md`. Let's start Slice 1 in **Mode A (Mentorship)**. Walk me through the LLD for `Property` and `WebhookEvent` and challenge me on the edge cases before we write tests."*
* **Building a slice directly once design is clear:**
  > *"Read `AGENTS.md`. Implement Slice 1 in **Mode B (Direct Execution)** using TDD: write the failing Pytest + Vitest tests first, then implement the FastAPI endpoint, Postgres migration, and `WebhookEventLogTable` UI."*
* **Adding an ADR after making a design decision:**
  > *"Document our decision to flag out-of-order events instead of buffering them in `docs/ADRs/ADR-001-out-of-order-handling.md` and update `docs/LLD.md`."*
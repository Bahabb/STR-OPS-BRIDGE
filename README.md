# str-ops-bridge

An **open-source, self-hosted sidecar reconciliation layer** for in-development short-term rental (STR) platforms.

`str-ops-bridge` sits beside a host STR platform over clean HTTP/JSON boundaries, absorbs messy external/internal webhooks, enforces strict cross-domain invariants across **reservations**, **checkout-anchored cleaning tasks**, and **financial ledger entries**, and routes ambiguous anomalies to a **human-in-the-loop conflict review queue**.

---

## Why `str-ops-bridge`?

Early-stage STR platforms often build booking CRUD, cleaning dispatch, and financial ledger tables independently—only to hit silent state drift in production from:
- Duplicate webhook retries
- Out-of-order OTA updates (`sequence_ts < last_event_ts`)
- Stay extensions or late cancellations desynchronizing cleaning tasks
- Timezone/DST checkout boundary bugs and floating-point money drift
- Cross-tenant data leakage

`str-ops-bridge` solves this as a standalone sidecar without requiring a rewrite of your core platform.

---

## Architecture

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
|  - Ingestion Guard (Idempotency + sequence_ts Ordering)           |
|  - Atomic Reconciler (Reservation <-> CleaningTask <-> Ledger)    |
|  - Conflict Review Queue + Operator Console (React + TS)          |
+-------------------------------------------------------------------+
```

---

## Core Domain Invariants

1. **Strict Multi-Tenancy:** Every table, foreign key, uniqueness constraint, query, and API call is scoped by `tenant_id`.
2. **Idempotent Ingestion:** Re-sending `(tenant_id, source, event_id)` returns `200 OK` (`duplicate_ignored`) with zero state mutations.
3. **Monotonic Ordering:** Events with `sequence_ts < reservation.last_event_ts` never regress newer state; they are logged as `out_of_order_flagged` and routed to `ConflictReviewItem`.
4. **Checkout-Anchored Cleaning Handoffs:** `CleaningTask` timestamps are derived from `checkout_utc` + `default_checkout_hour` in `Property.timezone` (IANA). `in_progress` or `completed` tasks are never silently overwritten.
5. **Exact Time & Money:** `Decimal` / `NUMERIC(12, 2)` only (never `float`); `TIMESTAMPTZ` (UTC) paired with IANA timezone strings.
6. **Human-in-the-Loop Boundary:** Ambiguous conflicts remain open in `ConflictReviewItem` until an operator explicitly resolves them.

---

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`asyncpg`), Alembic, PostgreSQL 16
- **Frontend:** React 18+, TypeScript (strict), Vite, Tailwind CSS
- **Quality & CI:** Pytest, Vitest, `ruff`, `mypy`, Docker Compose, GitHub Actions

---

## Quickstart

### 1. Boot with Docker Compose

```bash
docker compose up --build
```

- **Backend API:** `http://localhost:8000` (`GET /health`)
- **Frontend Operator Console:** `http://localhost:5173`
- **PostgreSQL 16:** `localhost:5433` (mapped from container `5432`)

### 2. Run Checks Locally

**Backend:**
```bash
cd backend
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/mypy app
```

**Frontend:**
```bash
cd frontend
npm test
npm run typecheck
npm run lint
```

---

## Repository Structure

```text
str-ops-bridge/
├── backend/          # FastAPI app, SQLAlchemy models, Alembic migrations, Pytest suite
├── frontend/         # React + TypeScript + Vite + Tailwind operator console
├── adapters/         # Thin reference adapters translating host events -> canonical envelope
├── scripts/          # Event replay & chaos simulator scripts
├── docs/             # HLD, LLD, Integration Guide, Development Plan, ADRs
├── docker-compose.yml
└── .github/workflows/ci.yml
```

---

## Documentation

- [High-Level Design (HLD)](docs/HLD.md)
- [Low-Level Design (LLD)](docs/LLD.md)
- [Sidecar Integration Guide](docs/INTEGRATION.md)
- [Development Plan](docs/DEVELOPMENT_PLAN.md)

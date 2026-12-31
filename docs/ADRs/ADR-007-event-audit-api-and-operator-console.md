# ADR-007: Event Audit API & Operator Console (STROPS-5)

- **Status:** Accepted
- **Date:** 2026-12-16
- **Story:** STROPS-5 (`GET /api/v1/events` + Operator Console UI)

## Context
Operations operators need a way to inspect ingested `WebhookEvent` records per tenant, replay/simulate canonical JSON events, and verify idempotency (`duplicate_ignored`) and monotonic ordering (`out_of_order_flagged`) end-to-end.

## Decisions

1. **Tenant-Scoped Audit Query (`GET /api/v1/events`)**
   - `tenant_id` is a required query parameter (`min_length=1, max_length=64`); requests without it fail fast with `422`.
   - Results are filtered strictly by `WebhookEvent.tenant_id == tenant_id`, ordered newest-first (`processed_at DESC, sequence_ts DESC`), and bounded by `limit` (`1..500`, default `100`).

2. **Direct Frontend-to-Backend Calls with Explicit CORS (No Dev Proxy)**
   - The React frontend (`frontend/src/api/events.ts`) targets `VITE_API_BASE_URL ?? "http://localhost:8000"` directly.
   - `backend/app/main.py` configures `CORSMiddleware` for `http://localhost:5173` and `http://127.0.0.1:5173` instead of routing API traffic through a Vite dev proxy.

3. **Operator Console Component Architecture**
   - `TenantSelector`: header control scoping both `EventSimulatorForm` payloads and `WebhookEventLogTable` queries to the active `tenant_id`.
   - `EventSimulatorForm`: canonical JSON editor with client-side JSON syntax validation, `New sample` preset, and live status/error feedback from `POST /api/v1/events`.
   - `WebhookEventLogTable`: newest-first audit table with distinct visual badges for `processed` (emerald), `duplicate_ignored` (slate), and `out_of_order_flagged` (amber).

## Consequences
- Cross-tenant data leakage is prevented at the query boundary.
- Both local and Dockerized frontend/backend setups share the same direct-CORS request path without proxy-specific rewrites.

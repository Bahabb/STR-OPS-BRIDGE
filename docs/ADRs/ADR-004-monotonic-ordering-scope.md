# ADR-004: Scoping Monotonic Ordering to `reservation.*` and `ledger.*` Events

- **Status:** Accepted (Amended 2026-12-16 by ADR-005)
- **Date:** 2026-12-16
- **Context:** `str-ops-bridge` (Phase 1 — Story 1.3 & Phase 2 — Slice 2)

---

## Context

`str-ops-bridge` ingests canonical webhook events via `POST /api/v1/events` and reconciles reservations, turnover cleaning tasks, and financial ledger entries. A natural architectural question is whether monotonic `sequence_ts` ordering should be enforced globally, per `event_type`, or per entity—and which event families require their own ordering guards.

## Decision

1. **Scope `reservation.*` ordering to `(tenant_id, reservation_external_ref)` across all `reservation.*` `event_type`s.**
   - An older `reservation.confirmed` arriving after a newer `reservation.cancelled` for the same `(tenant_id, reservation_external_ref)` must be flagged as `out_of_order_flagged`.
   - Unrelated reservations are unaffected.
2. **Scope `ledger.*` ordering to `(tenant_id, ledger_external_ref)` (Slice 2 / ADR-005).**
   - Because `ledger_entries` can originate from external OTAs, payment processors, and operational expenses (not only reservation lifecycle changes), `ledger.*` events require their own monotonic guard keyed by `(tenant_id, ledger_external_ref)`.
3. **Do not implement separate monotonic ordering for `cleaning.*` events in Slices 1–4.**
   - In the current architecture, `CleaningTask` state is derived from `reservation.*` events during reconciliation, and post-cleaning anomalies are routed to `ConflictReviewItem`.
   - If standalone inbound `cleaning.*` webhooks are introduced in future phases, the same monotonic guard pattern can be extended to them using `cleaning_task_id`.

## Consequences

- **Pros:**
  - Protects both reservation state and external/standalone financial ledger entries from out-of-order regression.
  - Keeps `cleaning.*` simple until standalone cleaning webhooks are needed.
- **Cons:**
  - `ledger.*` events must include `ledger_external_ref` in their payload.

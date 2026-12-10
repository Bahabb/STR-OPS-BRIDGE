# ADR-001: Flagging Out-of-Order Events vs. Delay-Buffer Queues

- **Status:** Accepted
- **Date:** 2026-12-09
- **Context:** `str-ops-bridge` (Phase 1 — Ingestion Guard & Monotonic Ordering)

---

## Context

External webhooks and host-platform events can arrive out of order due to network retries, worker restarts, or upstream queue delays (e.g., a `reservation.confirmed` event with `sequence_ts = 10:00Z` arriving after a `reservation.cancelled` event with `sequence_ts = 10:05Z`).

If `str-ops-bridge` blindly applies older events, it will regress newer booking, cleaning, and ledger state.

## Decision

When an inbound event has `sequence_ts < last_event_ts` for its target entity (e.g., `(tenant_id, reservation_external_ref)`):

1. **Persist** the `WebhookEvent` in `webhook_events` with `status = "out_of_order_flagged"`.
2. **Do not** mutate `Reservation`, `CleaningTask`, or `LedgerEntry`.
3. **Route** the anomaly to `ConflictReviewItem` (`conflict_type = "out_of_order_event"`) for explicit human-in-the-loop review.

We explicitly **reject** implementing a delay-buffer / reordering queue inside `str-ops-bridge`. If an upstream host platform requires event buffering or windowing, that responsibility belongs to the host platform or its message broker.

## Consequences

- **Pros:**
  - Zero artificial ingestion latency—events are acknowledged and audited immediately.
  - No complex timer/window state or distributed dead-letter buffer management inside the sidecar.
  - Protected state (e.g., cancelled bookings or completed cleanings) is never silently regressed.
- **Cons:**
  - Out-of-order events require an operator to review and resolve the resulting `ConflictReviewItem` via the API/UI.

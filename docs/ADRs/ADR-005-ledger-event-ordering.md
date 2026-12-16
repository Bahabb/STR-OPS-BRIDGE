# ADR-005: Monotonic Ordering Guard for `ledger.*` Events

- **Status:** Accepted
- **Date:** 2026-12-16
- **Context:** `str-ops-bridge` (Phase 1 / Phase 2 Design Review)

---

## Context

During Phase 1 design review for Story 1.3, we initially considered scoping monotonic `sequence_ts` ordering exclusively to `reservation.*` events, assuming `LedgerEntry` records were only derived downstream from reservation state changes.

However, in real-world short-term rental operations, `ledger_entries` originate from multiple independent external sources and non-reservation causes:
1. **Payment processors (Stripe, Adyen):** Chargebacks/disputes, dispute reversals, security deposit captures/releases, and partial refunds.
2. **OTAs (Airbnb, Booking.com, Vrbo):** Batch payouts, commission adjustments, and resolution-center damage claims.
3. **Operational / Property expenses:** Cleaning/maintenance vendor invoices, manual owner-statement adjustments, and local tax remittances.

Because these events arrive asynchronously from external systems—and many are not tied 1:1 to a single reservation—an out-of-order `ledger.*` webhook could silently corrupt financial reconciliation if left unguarded.

## Decision

1. **Extend the monotonic ordering guard to `ledger.*` events in Slice 2**, scoped to `(tenant_id, ledger_external_ref)` across all `ledger.*` `event_type`s.
2. Require `ledger_external_ref` on inbound `ledger.*` event payloads (rejecting missing refs with `422 Unprocessable Entity`).
3. If `event.sequence_ts < last_event_ts` for `(tenant_id, ledger_external_ref)`, persist the `WebhookEvent` as `out_of_order_flagged`, do not mutate `LedgerEntry`, and open a `ConflictReviewItem`.

## Consequences

- **Pros:**
  - Prevents out-of-order OTA payouts, Stripe disputes/refunds, and vendor adjustments from regressing ledger state.
  - Supports both reservation-linked and standalone ledger entries via `ledger_external_ref`.
- **Cons:**
  - Requires `ledger_external_ref` and `last_event_ts` tracking on `ledger_entries` in Slice 2.

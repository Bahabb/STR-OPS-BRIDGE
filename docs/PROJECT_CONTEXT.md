### Project & Career Context: str-ops-bridge

#### 1. Who I Am & My Background
* **Name:** Baha Eddine Boutadjine (based in Jijel, Algeria; available for full-time remote work alongside my Master's program).
* **Education:** Master's in Networks and Distributed Systems (expected July 2028) and Bachelor's in Computer Science (graduated July 2026), University of Jijel.
* **Core Stack:** Python, FastAPI, Node.js/Express, TypeScript, JavaScript, React, Java, C, REST, WebSockets; PostgreSQL, MySQL, NoSQL; Docker, Git, GitHub, GitHub Actions; Pytest, Vitest.
* **Languages:** English (C1 / IELTS 8.0), French (C1 / TCF 583), Arabic (native).
* **Relevant Experience & Repos:**
  * **Hotel Management System (client project):** Built full-stack web app (Node.js/Express, TypeScript, PostgreSQL, React) covering room bookings, inventory, and room cleaning workflows, deployed locally for the client.
  * **TradeAlert (`github.com/Bahabb/TradeAlert`):** Real-time trading alert & daily recap dashboard with a C bot posting signals over HTTP, Node/Express/TS backend + WebSockets, Zod validation, React/TS frontend, Vitest tests, and an `ADRs/` folder.
  * **Other projects:** Finance Stock Market Assistant, School Management System, and an ongoing Hair-salon Booking Mobile App.

#### 2. Strategic Positioning & Target Ecosystem
* **Target Ecosystem & Career Alignment:** Short-term rental (STR) operations and property management technology (inspired by real operational challenges seen in modern STR platforms like Base360.ai / The Flex, while remaining completely independent and open-source).
* **The Pivot — Open-Source Sidecar Reconciliation Layer:** Rather than building a closed, single-vendor prototype or claiming access to proprietary SaaS internals, `str-ops-bridge` is designed as a **genuine open-source, integratable sidecar reconciliation layer for in-development STR platforms**.
* **Why This Matters:** Early-stage and in-development STR platforms often build booking CRUD, cleaning dispatch, and financial ledger tables separately before hitting cross-domain race conditions, duplicate webhook retries, out-of-order updates, and timezone/currency drift. `str-ops-bridge` provides a standalone, self-hosted service with clean HTTP/JSON boundaries and swappable adapters so host platforms can offload state reconciliation and conflict review without rewriting their core architecture.

#### 3. What `str-ops-bridge` Is & Why It Exists
* Short-term rental operations span digital booking/payment state, physical turnover handoffs (checkout-anchored cleaning tasks), and financial ledger records across timezones and external webhooks.
* Operational failures happen at the seams: duplicate webhook retries, out-of-order events (`sequence_ts < last_event_ts`), stay extensions/cancellations desynchronizing cleaning tasks, timezone/checkout boundary errors, floating-point money drift, and cross-tenant data leakage.
* `str-ops-bridge` is a **sidecar state & handoff reconciliation and conflict-review service** built using **Python 3.12, FastAPI, Pydantic v2, SQLAlchemy/asyncpg, PostgreSQL 16, React + TypeScript, Docker Compose, Pytest, and GitHub Actions**.
* **Scope Refinement:** Guest/cleaner messaging and chat transport are explicitly excluded so the system stays laser-focused on deterministic event ingestion, cross-domain state reconciliation, and human-in-the-loop conflict resolution.

#### 4. Core Domain Entities & Invariants
* **Strict multi-tenancy:** Every table, query, and idempotency/uniqueness key is scoped by `tenant_id`.
* **Entities:**
  * `Property`: `id`, `tenant_id`, `name`, `timezone` (IANA), `default_checkout_hour`.
  * `WebhookEvent`: `id`, `tenant_id`, `source`, `event_id` (unique per `tenant_id` + `source`), `event_type`, `sequence_ts`, `payload_json`, `status` (`processed` | `duplicate_ignored` | `out_of_order_flagged`), `processed_at`.
  * `Reservation`: `id`, `tenant_id`, `property_id`, `external_ref`, `guest_name`, `checkin_utc`, `checkout_utc`, `status` (`confirmed` | `modified` | `checked_in` | `checked_out` | `cancelled`), `total_amount` (`NUMERIC(12,2)`), `currency`, `last_event_ts`.
  * `CleaningTask`: `id`, `tenant_id`, `property_id`, `reservation_id`, `scheduled_start_utc`, `property_local_time`, `status` (`scheduled` | `rescheduled` | `in_progress` | `completed` | `cancelled`), `notes`.
  * `LedgerEntry`: `id`, `tenant_id`, `reservation_id`, `entry_type` (`booking_charge` | `modification_delta` | `refund` | `payout`), `expected_amount` (`NUMERIC(12,2)`), `recorded_amount` (`NUMERIC(12,2)`), `currency`, `reconciliation_status` (`matched` | `discrepancy_flagged`).
  * `ConflictReviewItem`: `id`, `tenant_id`, `property_id`, `reservation_id`, `webhook_event_id`, `conflict_type`, `urgency`, `suggested_action`, `status` (`open` | `approved` | `resolved`), `resolved_by`.
* **Key Rules:**
  * Duplicate `event_id` per `(tenant_id, source)` $\rightarrow$ idempotent no-op (`duplicate_ignored`).
  * Out-of-order `sequence_ts < last_event_ts` $\rightarrow$ do not regress active/newer state; log `out_of_order_flagged` and route conflicts to `ConflictReviewItem`.
  * `reservation.extended` / `modified` $\rightarrow$ update `checkout_utc`, move `scheduled`/`rescheduled` `CleaningTask` to the new checkout time (`rescheduled`), and log `modification_delta`.
  * `reservation.cancelled` $\rightarrow$ mark `cancelled`, cancel pending `scheduled`/`rescheduled` `CleaningTask` (or flag in `ConflictReviewItem` if already `in_progress`/`completed`), and reconcile `refund`/`payout`.
  * Money $\rightarrow$ `Decimal` / `NUMERIC(12,2)` only; timestamps $\rightarrow$ UTC + property IANA timezone.
  * Human-in-the-loop boundary $\rightarrow$ ambiguous conflicts and post-cleaning cancellations require explicit operator approval before mutating protected state.

#### 5. How to Collaborate & Build This Project
* **Documentation & Specs:** Maintain consistent **General Explanation**, **High-Level Design (HLD)**, **Low-Level Design (LLD)**, **Integration Guide**, and **ADRs** (`docs/`).
* **Vertical Slices:** Build and verify incrementally—Slice 1 (Ingestion, Idempotency & Ordering), Slice 2 (Cross-Domain State Reconciliation), Slice 3 (Conflict Review Queue, Adapters & Operator UI).
* **Real Engineering Mentorship:** Reason through trade-offs, edge cases, and failure modes before writing boilerplate; verify invariants with real PostgreSQL tests in Docker Compose and CI.
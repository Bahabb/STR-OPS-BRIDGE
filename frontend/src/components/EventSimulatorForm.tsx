import { FormEvent, useEffect, useState } from "react";
import {
  CanonicalEventIn,
  EventIngestionOut,
  ingestEvent,
} from "../api/events";
import styles from "./EventSimulatorForm.module.css";

interface EventSimulatorFormProps {
  activeTenant: string;
  onEventIngested?: (result: EventIngestionOut) => void;
}

function buildDefaultPayload(tenantId: string): string {
  const sample: CanonicalEventIn = {
    tenant_id: tenantId,
    source: "guesty",
    event_id: `evt-${Date.now()}`,
    sequence_ts: new Date().toISOString(),
    event_type: "reservation.created",
    payload: {
      property_external_ref: "prop-101",
      reservation_external_ref: "res-5001",
      total_amount: "420.00",
    },
  };
  return JSON.stringify(sample, null, 2);
}

export function EventSimulatorForm({
  activeTenant,
  onEventIngested,
}: EventSimulatorFormProps) {
  const [jsonInput, setJsonInput] = useState<string>(() =>
    buildDefaultPayload(activeTenant),
  );
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<EventIngestionOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setJsonInput((prev) => {
      try {
        const parsed = JSON.parse(prev) as Partial<CanonicalEventIn>;
        return JSON.stringify({ ...parsed, tenant_id: activeTenant }, null, 2);
      } catch {
        return buildDefaultPayload(activeTenant);
      }
    });
  }, [activeTenant]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);

    let parsed: CanonicalEventIn;
    try {
      parsed = JSON.parse(jsonInput) as CanonicalEventIn;
    } catch {
      setError("Invalid JSON syntax. Check brackets, quotes, and commas.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await ingestEvent({
        ...parsed,
        tenant_id: parsed.tenant_id || activeTenant,
      });
      setResult(response);
      onEventIngested?.(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest event");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="console-panel">
      <div className="console-panel-header">
        <div>
          <h2 className="console-panel-title">Event simulator</h2>
          <p className="console-panel-subtitle">
            Replay or send a canonical JSON event to POST /api/v1/events.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setJsonInput(buildDefaultPayload(activeTenant));
            setError(null);
            setResult(null);
          }}
          className="console-btn-secondary"
        >
          New sample
        </button>
      </div>

      <form onSubmit={handleSubmit} className={styles.form}>
        <label htmlFor="event-json-input" className={styles.srOnly}>
          Canonical event JSON
        </label>
        <textarea
          id="event-json-input"
          value={jsonInput}
          onChange={(e) => setJsonInput(e.target.value)}
          rows={13}
          spellCheck={false}
          className={styles.textarea}
        />

        <div className={styles.actions}>
          <button
            type="submit"
            disabled={submitting}
            className="console-btn-primary"
          >
            {submitting ? "Sending event..." : "Send event"}
          </button>

          {result && (
            <div role="status" className={styles.statusBox}>
              Status:{" "}
              <span className={styles.statusValue}>{result.status}</span>
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="console-alert-error">
            {error}
          </div>
        )}
      </form>
    </section>
  );
}

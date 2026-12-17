import { FormEvent, useEffect, useState } from "react";
import {
  CanonicalEventIn,
  EventIngestionOut,
  ingestEvent,
} from "../api/events";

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
    <section className="rounded-lg border border-[#22303C] bg-[#111A22] p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[#E6EDF3]">
            Event simulator
          </h2>
          <p className="mt-0.5 text-xs text-[#8B9BB0]">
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
          className="rounded border border-[#22303C] px-2.5 py-1 text-xs text-[#8B9BB0] transition-colors hover:border-[#374B5E] hover:text-[#E6EDF3]"
        >
          New sample
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        <label htmlFor="event-json-input" className="sr-only">
          Canonical event JSON
        </label>
        <textarea
          id="event-json-input"
          value={jsonInput}
          onChange={(e) => setJsonInput(e.target.value)}
          rows={13}
          spellCheck={false}
          className="w-full rounded-md border border-[#22303C] bg-[#0B1117] p-3 font-mono text-xs leading-relaxed text-[#E6EDF3] outline-none transition-colors focus:border-[#10B981] focus:ring-1 focus:ring-[#10B981]"
        />

        <div className="flex items-center justify-between gap-3">
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-[#10B981] px-4 py-2 text-xs font-semibold text-[#0B1117] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? "Sending event..." : "Send event"}
          </button>

          {result && (
            <div
              role="status"
              className="rounded border border-[#22303C] bg-[#0B1117] px-3 py-1.5 font-mono text-xs text-[#E6EDF3]"
            >
              Status: <span className="font-semibold text-[#10B981]">{result.status}</span>
            </div>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-xs text-rose-200"
          >
            {error}
          </div>
        )}
      </form>
    </section>
  );
}

/// <reference types="vite/client" />

export type EventStatus =
  | "processed"
  | "duplicate_ignored"
  | "out_of_order_flagged";

export interface EventPayload {
  property_external_ref: string;
  reservation_external_ref?: string | null;
  total_amount?: string | number | null;
  [key: string]: unknown;
}

export interface CanonicalEventIn {
  tenant_id: string;
  source: string;
  event_id: string;
  sequence_ts: string;
  event_type: string;
  payload: EventPayload;
}

export interface EventIngestionOut {
  status: EventStatus;
  event_id: string;
  tenant_id: string;
  id?: string | null;
}

export interface WebhookEventOut {
  id: string;
  tenant_id: string;
  source: string;
  event_id: string;
  event_type: string;
  sequence_ts: string;
  payload_json: Record<string, unknown>;
  status: EventStatus | string;
  processed_at: string;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export async function fetchEvents(
  tenantId: string,
  limit = 100,
): Promise<WebhookEventOut[]> {
  const params = new URLSearchParams({
    tenant_id: tenantId,
    limit: String(limit),
  });
  const response = await fetch(`${API_BASE}/api/v1/events?${params.toString()}`);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load events (${response.status})`);
  }
  return (await response.json()) as WebhookEventOut[];
}

export async function ingestEvent(
  event: CanonicalEventIn,
): Promise<EventIngestionOut> {
  const response = await fetch(`${API_BASE}/api/v1/events`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(event),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to ingest event (${response.status})`);
  }
  return (await response.json()) as EventIngestionOut;
}

import { WebhookEventOut } from "../api/events";

interface WebhookEventLogTableProps {
  events: WebhookEventOut[];
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

const STATUS_BADGE_STYLES: Record<string, string> = {
  processed:
    "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  duplicate_ignored:
    "border-slate-500/30 bg-slate-500/15 text-slate-300",
  out_of_order_flagged:
    "border-amber-500/40 bg-amber-500/15 text-amber-300",
};

function getStatusBadgeClass(status: string): string {
  return (
    STATUS_BADGE_STYLES[status] ??
    "border-[#22303C] bg-[#0B1117] text-[#8B9BB0]"
  );
}

export function WebhookEventLogTable({
  events,
  loading = false,
  error = null,
  onRefresh,
}: WebhookEventLogTableProps) {
  return (
    <section className="rounded-lg border border-[#22303C] bg-[#111A22] p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[#E6EDF3]">
            Webhook event audit log
          </h2>
          <p className="mt-0.5 text-xs text-[#8B9BB0]">
            Newest-first stream scoped to the active tenant.
          </p>
        </div>
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="rounded border border-[#22303C] px-2.5 py-1 text-xs text-[#8B9BB0] transition-colors hover:border-[#374B5E] hover:text-[#E6EDF3] disabled:opacity-50"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-md border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-xs text-rose-200"
        >
          {error}
        </div>
      )}

      {events.length === 0 && !loading ? (
        <div className="rounded-md border border-dashed border-[#22303C] bg-[#0B1117] px-4 py-8 text-center text-xs text-[#8B9BB0]">
          No webhook events recorded for this tenant yet. Send an event from the simulator to inspect it here.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#22303C] text-[#8B9BB0]">
                <th className="py-2 pr-3 font-medium">Event ID</th>
                <th className="py-2 pr-3 font-medium">Type</th>
                <th className="py-2 pr-3 font-medium">Source</th>
                <th className="py-2 pr-3 font-medium">Status</th>
                <th className="py-2 font-medium">Sequence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#22303C]/60">
              {events.map((evt) => (
                <tr key={evt.id} className="hover:bg-[#0B1117]/60">
                  <td className="py-2.5 pr-3 font-mono text-[#E6EDF3]">
                    {evt.event_id}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[#8B9BB0]">
                    {evt.event_type}
                  </td>
                  <td className="py-2.5 pr-3 text-[#8B9BB0]">{evt.source}</td>
                  <td className="py-2.5 pr-3">
                    <span
                      className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[11px] font-medium ${getStatusBadgeClass(
                        evt.status,
                      )}`}
                    >
                      {evt.status}
                    </span>
                  </td>
                  <td className="py-2.5 font-mono text-[11px] text-[#8B9BB0]">
                    {evt.sequence_ts}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

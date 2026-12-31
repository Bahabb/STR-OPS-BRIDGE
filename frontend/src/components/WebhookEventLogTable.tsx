import { WebhookEventOut } from "../api/events";
import styles from "./WebhookEventLogTable.module.css";

interface WebhookEventLogTableProps {
  events: WebhookEventOut[];
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

const KNOWN_STATUS_CLASSES: Record<string, string> = {
  processed: "console-badge--processed",
  duplicate_ignored: "console-badge--duplicate_ignored",
  out_of_order_flagged: "console-badge--out_of_order_flagged",
};

function getStatusBadgeClass(status: string): string {
  const variant = KNOWN_STATUS_CLASSES[status];
  return variant ? `console-badge ${variant}` : "console-badge";
}

export function WebhookEventLogTable({
  events,
  loading = false,
  error = null,
  onRefresh,
}: WebhookEventLogTableProps) {
  return (
    <section className="console-panel">
      <div className="console-panel-header">
        <div>
          <h2 className="console-panel-title">Webhook event audit log</h2>
          <p className="console-panel-subtitle">
            Newest-first stream scoped to the active tenant.
          </p>
        </div>
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="console-btn-secondary"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className={`console-alert-error ${styles.errorSpacing}`}>
          {error}
        </div>
      )}

      {events.length === 0 && !loading ? (
        <div className={styles.emptyState}>
          No webhook events recorded for this tenant yet. Send an event from the simulator to inspect it here.
        </div>
      ) : (
        <div className={styles.tableWrapper}>
          <table className={styles.table}>
            <thead>
              <tr className={styles.theadRow}>
                <th className={styles.th}>Event ID</th>
                <th className={styles.th}>Type</th>
                <th className={styles.th}>Source</th>
                <th className={styles.th}>Status</th>
                <th className={styles.thLast}>Sequence</th>
              </tr>
            </thead>
            <tbody className={styles.tbody}>
              {events.map((evt) => (
                <tr key={evt.id} className={styles.row}>
                  <td className={styles.cellEventId}>{evt.event_id}</td>
                  <td className={styles.cellMonoMuted}>{evt.event_type}</td>
                  <td className={styles.cellMuted}>{evt.source}</td>
                  <td className={styles.cellStatus}>
                    <span className={getStatusBadgeClass(evt.status)}>
                      {evt.status}
                    </span>
                  </td>
                  <td className={styles.cellSequence}>{evt.sequence_ts}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

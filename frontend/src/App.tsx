import { useCallback, useEffect, useState } from "react";
import { fetchEvents, WebhookEventOut } from "./api/events";
import styles from "./App.module.css";
import { EventSimulatorForm } from "./components/EventSimulatorForm";
import { TenantSelector } from "./components/TenantSelector";
import { WebhookEventLogTable } from "./components/WebhookEventLogTable";

const DEFAULT_TENANTS = ["tenant-alpha", "tenant-beta", "tenant-gamma"];

export default function App() {
  const [activeTenant, setActiveTenant] = useState<string>(DEFAULT_TENANTS[0]);
  const [events, setEvents] = useState<WebhookEventOut[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async (tenantId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchEvents(tenantId);
      setEvents(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load events");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadEvents(activeTenant);
  }, [activeTenant, loadEvents]);

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={styles.headerInner}>
          <div className={styles.brand}>
            <h1 className={styles.title}>str-ops-bridge</h1>
            <span className="console-badge console-badge--processed">
              Sidecar Operator Console
            </span>
          </div>
          <TenantSelector
            tenants={DEFAULT_TENANTS}
            activeTenant={activeTenant}
            onChange={setActiveTenant}
          />
        </div>
      </header>

      <main className={styles.main}>
        <div className={styles.grid}>
          <div className={styles.simulatorCol}>
            <EventSimulatorForm
              activeTenant={activeTenant}
              onEventIngested={() => {
                void loadEvents(activeTenant);
              }}
            />
          </div>
          <div className={styles.logCol}>
            <WebhookEventLogTable
              events={events}
              loading={loading}
              error={error}
              onRefresh={() => {
                void loadEvents(activeTenant);
              }}
            />
          </div>
        </div>
      </main>
    </div>
  );
}

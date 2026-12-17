import { useCallback, useEffect, useState } from "react";
import { fetchEvents, WebhookEventOut } from "./api/events";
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
    <div className="min-h-screen bg-[#0B1117] text-[#E6EDF3]">
      <header className="border-b border-[#22303C] bg-[#111A22] px-6 py-3.5">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <h1 className="text-base font-semibold tracking-tight text-[#E6EDF3]">
              str-ops-bridge
            </h1>
            <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-xs font-medium text-emerald-300">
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

      <main className="mx-auto max-w-7xl px-6 py-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <EventSimulatorForm
              activeTenant={activeTenant}
              onEventIngested={() => {
                void loadEvents(activeTenant);
              }}
            />
          </div>
          <div className="lg:col-span-7">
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

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as eventsApi from "../api/events";
import { EventSimulatorForm } from "./EventSimulatorForm";
import { TenantSelector } from "./TenantSelector";
import { WebhookEventLogTable } from "./WebhookEventLogTable";

describe("TenantSelector", () => {
  it("renders tenants and calls onChange when switched", () => {
    const onChange = vi.fn();
    render(
      <TenantSelector
        tenants={["tenant-alpha", "tenant-beta"]}
        activeTenant="tenant-alpha"
        onChange={onChange}
      />,
    );

    const select = screen.getByLabelText("Active tenant") as HTMLSelectElement;
    expect(select.value).toBe("tenant-alpha");

    fireEvent.change(select, { target: { value: "tenant-beta" } });
    expect(onChange).toHaveBeenCalledWith("tenant-beta");
  });
});

describe("EventSimulatorForm", () => {
  it("submits canonical JSON and displays response status", async () => {
    const ingestSpy = vi.spyOn(eventsApi, "ingestEvent").mockResolvedValue({
      status: "processed",
      event_id: "evt-123",
      tenant_id: "tenant-alpha",
      id: "uuid-1",
    });
    const onEventIngested = vi.fn();

    render(
      <EventSimulatorForm
        activeTenant="tenant-alpha"
        onEventIngested={onEventIngested}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Send event" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("processed");
    });
    expect(ingestSpy).toHaveBeenCalledTimes(1);
    expect(onEventIngested).toHaveBeenCalledTimes(1);
    ingestSpy.mockRestore();
  });

  it("shows validation error on invalid JSON", () => {
    render(<EventSimulatorForm activeTenant="tenant-alpha" />);
    const textarea = screen.getByLabelText("Canonical event JSON");
    fireEvent.change(textarea, { target: { value: "{invalid json" } });
    fireEvent.click(screen.getByRole("button", { name: "Send event" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Invalid JSON syntax");
  });
});

describe("WebhookEventLogTable", () => {
  it("renders distinct status badges for processed, duplicate_ignored, and out_of_order_flagged", () => {
    const events: eventsApi.WebhookEventOut[] = [
      {
        id: "1",
        tenant_id: "tenant-alpha",
        source: "guesty",
        event_id: "evt-1",
        event_type: "reservation.created",
        sequence_ts: "2026-12-16T10:00:00Z",
        payload_json: { property_external_ref: "prop-1" },
        status: "processed",
        processed_at: "2026-12-16T10:00:01Z",
      },
      {
        id: "2",
        tenant_id: "tenant-alpha",
        source: "guesty",
        event_id: "evt-2",
        event_type: "reservation.created",
        sequence_ts: "2026-12-16T10:01:00Z",
        payload_json: { property_external_ref: "prop-1" },
        status: "duplicate_ignored",
        processed_at: "2026-12-16T10:01:01Z",
      },
      {
        id: "3",
        tenant_id: "tenant-alpha",
        source: "guesty",
        event_id: "evt-3",
        event_type: "reservation.updated",
        sequence_ts: "2026-12-16T09:59:00Z",
        payload_json: { property_external_ref: "prop-1" },
        status: "out_of_order_flagged",
        processed_at: "2026-12-16T10:02:01Z",
      },
    ];

    render(<WebhookEventLogTable events={events} />);

    const processedBadge = screen.getByText("processed");
    const duplicateBadge = screen.getByText("duplicate_ignored");
    const outOfOrderBadge = screen.getByText("out_of_order_flagged");

    expect(processedBadge.className).toContain("console-badge--processed");
    expect(duplicateBadge.className).toContain("console-badge--duplicate_ignored");
    expect(outOfOrderBadge.className).toContain("console-badge--out_of_order_flagged");
  });
});

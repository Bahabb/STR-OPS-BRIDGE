import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as eventsApi from "./api/events";
import App from "./App";

describe("App", () => {
  it("renders the operator console and scopes event fetches to the active tenant", async () => {
    const fetchSpy = vi
      .spyOn(eventsApi, "fetchEvents")
      .mockResolvedValue([]);

    render(<App />);

    expect(screen.getByText(/str-ops-bridge/i)).toBeInTheDocument();
    expect(screen.getByText("Event simulator")).toBeInTheDocument();
    expect(screen.getByText("Webhook event audit log")).toBeInTheDocument();

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith("tenant-alpha");
    });

    const select = screen.getByLabelText("Active tenant");
    fireEvent.change(select, { target: { value: "tenant-beta" } });

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith("tenant-beta");
    });

    fetchSpy.mockRestore();
  });
});

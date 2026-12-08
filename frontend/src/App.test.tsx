import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("App", () => {
  it("renders the str-ops-bridge operator console header", () => {
    render(<App />);
    expect(screen.getByText(/str-ops-bridge/i)).toBeInTheDocument();
  });
});

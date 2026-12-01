import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "@/App";
import { healthPayload, json, mockApi } from "./fixtures";

describe("App", () => {
  it("renders the home page and reports backend health", async () => {
    mockApi({ "GET /system/health": () => json(healthPayload) });

    render(<App />);

    expect(screen.getByRole("heading", { name: /^scrapable$/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/url to scrape/i)).toBeInTheDocument();
    expect(await screen.findByText("Connected")).toBeInTheDocument();
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.queryByText(/phase \d/i)).not.toBeInTheDocument();
  });

  it("shows the backend as offline when health fails", async () => {
    mockApi({ "GET /system/health": () => json({ detail: "down" }, 503) });

    render(<App />);

    expect(await screen.findByText("Offline", undefined, { timeout: 3000 })).toBeInTheDocument();
  });
});

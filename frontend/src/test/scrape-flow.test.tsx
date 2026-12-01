import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "@/App";
import { healthPayload, jobPayload, json, mockApi, scrapeResultPayload } from "./fixtures";

function startScrape(url = "example.com") {
  fireEvent.change(screen.getByLabelText(/url to scrape/i), { target: { value: url } });
  fireEvent.click(screen.getByRole("button", { name: /start scrape/i }));
}

describe("scrape flow", () => {
  it("submits a job, polls it and renders the result", async () => {
    const api = mockApi({
      "GET /system/health": () => json(healthPayload),
      "POST /scrape/jobs": ({ body }) => {
        expect(body).toMatchObject({ url: "https://example.com/", pagination_mode: "current" });
        return json(jobPayload("queued"), 202);
      },
      "GET /scrape/jobs/job-123": () => json(jobPayload("completed", { result: scrapeResultPayload })),
    });

    render(<App />);
    startScrape();

    expect(await screen.findByRole("heading", { name: "Example Domain" })).toBeInTheDocument();
    expect(screen.getByText("General website", { selector: "h3" })).toBeInTheDocument();
    expect(api.calls).toContain("POST /scrape/jobs");
  });

  it("cancels a running job from the progress card", async () => {
    let cancelled = false;
    const api = mockApi({
      "GET /system/health": () => json(healthPayload),
      "POST /scrape/jobs": () => json(jobPayload("queued"), 202),
      "GET /scrape/jobs/job-123": () => json(jobPayload(cancelled ? "cancelled" : "running")),
      "POST /scrape/jobs/job-123/cancel": () => {
        cancelled = true;
        return json(jobPayload("cancelled"));
      },
    });

    render(<App />);
    startScrape();

    fireEvent.click(await screen.findByRole("button", { name: /cancel/i }));

    expect(await screen.findByText("Scrape cancelled", undefined, { timeout: 3000 })).toBeInTheDocument();
    expect(api.calls).toContain("POST /scrape/jobs/job-123/cancel");
    expect(screen.queryByText(/scrape failed/i)).not.toBeInTheDocument();
  });

  it("shows server errors to the user", async () => {
    mockApi({
      "GET /system/health": () => json(healthPayload),
      "POST /scrape/jobs": () =>
        json({ detail: "This address points to a private or internal network and cannot be scraped." }, 400),
    });

    render(<App />);
    startScrape("intranet.example");

    expect(await screen.findAllByText(/private or internal network/i)).not.toHaveLength(0);
  });
});

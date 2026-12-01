import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { baseRoutes, jobPayload, json, mockApi, storedResultPayload } from "./fixtures";
import { renderApp } from "./render";

describe("scrape flow", () => {
  it("submits a scrape, follows the job and lands on the result", async () => {
    const api = mockApi({
      ...baseRoutes,
      "POST /scrape/jobs": ({ body }) => {
        expect(body).toMatchObject({
          url: "https://example.com/",
          paginationMode: "current",
          enableInfiniteScroll: true,
          timeoutMs: 30000,
        });
        return json(jobPayload("queued"), 202);
      },
      "GET /scrape/jobs/job-123": () => json(jobPayload("completed")),
      "GET /results/result-1": () => json(storedResultPayload),
    });

    const { user } = renderApp("/");
    await user.type(await screen.findByLabelText("Page address"), "example.com");
    await user.click(screen.getByRole("button", { name: "Scrape" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Example Domain" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/r/result-1");
    expect(api.calls).toContain("POST /scrape/jobs");
  });

  it("remembers pagination options between visits", async () => {
    mockApi(baseRoutes);
    const first = renderApp("/");
    await first.user.click(await screen.findByRole("radio", { name: "Follow pages" }));
    expect(screen.getByLabelText(/Up to/)).toHaveValue(3);
    first.unmount();

    renderApp("/");
    expect(await screen.findByRole("radio", { name: "Follow pages" })).toHaveAttribute("data-state", "on");
  });

  it("rejects an invalid address without calling the API", async () => {
    const api = mockApi(baseRoutes);
    const { user } = renderApp("/");
    await user.type(await screen.findByLabelText("Page address"), "not a url");
    await user.click(screen.getByRole("button", { name: "Scrape" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Enter a full web address");
    expect(api.calls).not.toContain("POST /scrape/jobs");
  });

  it("shows server errors under the address field", async () => {
    mockApi({
      ...baseRoutes,
      "POST /scrape/jobs": () =>
        json({ detail: "This address points to a private or internal network and cannot be scraped." }, 400),
    });
    const { user } = renderApp("/");
    await user.type(await screen.findByLabelText("Page address"), "intranet.example");
    await user.click(screen.getByRole("button", { name: "Scrape" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("private or internal network");
  });

  it("cancels a running job from its page", async () => {
    let cancelled = false;
    const api = mockApi({
      ...baseRoutes,
      "GET /scrape/jobs/job-123": () => json(jobPayload(cancelled ? "cancelled" : "running")),
      "POST /scrape/jobs/job-123/cancel": () => {
        cancelled = true;
        return json(jobPayload("running", { stage: "Cancelling scrape..." }));
      },
    });

    const { user } = renderApp("/jobs/job-123");
    await user.click(await screen.findByRole("button", { name: "Cancel scrape" }));

    expect(
      await screen.findByText("You cancelled this scrape before it finished.", undefined, { timeout: 3000 })
    ).toBeInTheDocument();
    expect(api.calls).toContain("POST /scrape/jobs/job-123/cancel");
    expect(screen.getByRole("link", { name: "Try again" })).toHaveAttribute(
      "href",
      "/?url=https%3A%2F%2Fexample.com%2F"
    );
  });

  it("explains failed scrapes", async () => {
    mockApi({
      ...baseRoutes,
      "GET /scrape/jobs/job-123": () => json(jobPayload("failed", { error: "Target page responded with status 404." })),
    });
    renderApp("/jobs/job-123");
    expect(await screen.findByRole("alert")).toHaveTextContent("Target page responded with status 404.");
  });

  it("reports unknown jobs", async () => {
    mockApi({ ...baseRoutes, "GET /scrape/jobs/nope": () => json({ detail: "Scrape job was not found." }, 404) });
    renderApp("/jobs/nope");
    expect(await screen.findByRole("heading", { name: "This scrape doesn't exist" })).toBeInTheDocument();
  });
});

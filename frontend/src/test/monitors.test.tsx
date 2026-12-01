import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  baselineRun,
  baseRoutes,
  changedRun,
  json,
  mockApi,
  monitorPayload,
  storedResultPayload,
} from "./fixtures";
import { renderApp } from "./render";

const detailRoutes = (overrides: Record<string, unknown> = {}) => ({
  ...baseRoutes,
  "GET /monitors/monitor-1": () => json(monitorPayload(overrides)),
  "GET /monitors/monitor-1/runs": () => json({ items: [changedRun, baselineRun], nextCursor: null }),
});

describe("monitors", () => {
  it("lists monitors with their status", async () => {
    mockApi({
      ...baseRoutes,
      "GET /monitors": () =>
        json({
          items: [
            monitorPayload(),
            monitorPayload({ id: "m2", name: "Job board", enabled: false, consecutiveFailures: 10 }),
          ],
        }),
    });
    renderApp("/monitors");

    expect(await screen.findByRole("link", { name: "Book prices" })).toHaveAttribute("href", "/monitors/monitor-1");
    expect(screen.getByText("Changed at the last check")).toHaveClass("mark");
    expect(screen.getByText("Paused after repeated failures")).toBeInTheDocument();
    expect(screen.getAllByText("Every day")).toHaveLength(2);
  });

  it("shows changes on the timeline with before and after values", async () => {
    mockApi(detailRoutes());
    const { user } = renderApp("/monitors/monitor-1");

    expect(await screen.findByRole("heading", { level: 1, name: "Book prices" })).toBeInTheDocument();
    expect(await screen.findByText("1 added, 1 changed")).toHaveClass("mark");
    expect(screen.getByText("Baseline recorded")).toBeInTheDocument();
    expect(screen.getByText(/First check: this is the baseline/)).toBeInTheDocument();
    expect(screen.getByText("Alert sent")).toBeInTheDocument();

    await user.click(screen.getByText("Show changes in Product list"));
    const changes = screen.getByText("Show changes in Product list").closest("details")!;
    expect(within(changes).getByText("£3", { selector: "del" })).toBeInTheDocument();
    expect(within(changes).getByText("£3.50", { selector: "ins" })).toBeInTheDocument();
    expect(within(changes).getByText("Chai", { selector: "ins" })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "View result" })[0]).toHaveAttribute("href", "/r/result-2");
  });

  it("checks now, pauses and sends a test alert", async () => {
    const api = mockApi({
      ...detailRoutes(),
      "POST /monitors/monitor-1/run": () => json({ ...changedRun, id: "run-3", status: "running" }, 202),
      "PUT /monitors/monitor-1": ({ body }) => {
        expect(body).toMatchObject({ enabled: false, name: "Book prices", intervalMinutes: 1440 });
        return json(monitorPayload({ enabled: false }));
      },
      "POST /monitors/monitor-1/test-notification": () =>
        json({ channels: { webhook: "Webhook responded with HTTP 404" } }),
    });
    const { user } = renderApp("/monitors/monitor-1");

    await user.click(await screen.findByRole("button", { name: "Check now" }));
    expect(await screen.findByText("Check started")).toBeInTheDocument();

    await user.click(screen.getByRole("switch"));
    expect(await screen.findByText("Monitor paused")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Send a test alert" }));
    expect(await screen.findByText("Webhook: Webhook responded with HTTP 404")).toBeInTheDocument();
    expect(api.calls).toEqual(
      expect.arrayContaining(["POST /monitors/monitor-1/run", "PUT /monitors/monitor-1", "POST /monitors/monitor-1/test-notification"])
    );
  });

  it("creates a monitor prefilled from a result", async () => {
    mockApi({
      ...baseRoutes,
      "GET /results/result-1": () => json({ ...storedResultPayload, recipeId: "recipe-1", monitorId: null }),
      "GET /recipes": () =>
        json({
          items: [
            {
              id: "recipe-1",
              name: "Quotes",
              description: "",
              site: "example.com",
              itemSelector: "div.quote",
              fields: [{ name: "Text", selector: "", attribute: "text", multiple: false }],
              createdAt: "2026-12-01T00:00:00Z",
              updatedAt: "2026-12-01T00:00:00Z",
            },
          ],
        }),
      "POST /monitors": ({ body }) => {
        expect(body).toMatchObject({
          name: "Changes on Example Domain",
          url: "https://example.com/",
          recipeId: "recipe-1",
          intervalMinutes: 60,
          webhookUrl: "https://hooks.example.com/x",
          email: null,
          keyField: null,
        });
        return json(monitorPayload({ id: "monitor-9" }), 201);
      },
      "GET /monitors/monitor-9": () => json(monitorPayload({ id: "monitor-9" })),
      "GET /monitors/monitor-9/runs": () => json({ items: [], nextCursor: null }),
    });
    const { user } = renderApp("/r/result-1");

    await user.click(await screen.findByRole("link", { name: "Monitor this page" }));
    expect(await screen.findByLabelText("Page address")).toHaveValue("https://example.com/");
    await waitFor(() => expect(screen.getByLabelText("Extract with")).toHaveValue("recipe-1"));
    expect(screen.getByLabelText("Email")).toBeDisabled();

    await user.selectOptions(screen.getByLabelText("Check"), "60");
    await user.type(screen.getByLabelText("Webhook"), "https://hooks.example.com/x");
    await user.click(screen.getByRole("button", { name: "Create monitor" }));

    await waitFor(() => expect(window.location.pathname).toBe("/monitors/monitor-9"));
  });

  it("shows server validation errors", async () => {
    mockApi({
      ...baseRoutes,
      "POST /monitors": () => json({ detail: "Webhook address refused: private network" }, 400),
    });
    const { user } = renderApp("/monitors/new");
    await user.type(await screen.findByLabelText("Page address"), "example.com");
    await user.click(screen.getByRole("button", { name: "Create monitor" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Webhook address refused");
  });
});

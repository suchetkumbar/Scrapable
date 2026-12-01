import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { baseRoutes, json, mockApi, storedResultPayload } from "./fixtures";
import { renderApp } from "./render";

const routes = { ...baseRoutes, "GET /results/result-1": () => json(storedResultPayload) };

describe("result page", () => {
  it("shows the summary and filters links by site", async () => {
    mockApi(routes);
    const { user } = renderApp("/r/result-1");

    expect(await screen.findByRole("heading", { level: 1, name: "Example Domain" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Links" }));
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(3);

    await user.click(screen.getByRole("radio", { name: "This site" }));
    expect(within(screen.getByRole("table")).getByText("About us")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).queryByText("More information")).not.toBeInTheDocument();
  });

  it("highlights search matches in the text", async () => {
    mockApi(routes);
    const { user } = renderApp("/r/result-1");
    await user.click(await screen.findByRole("tab", { name: "Text" }));
    await user.type(screen.getByLabelText("Search text"), "illustrative");

    expect(screen.getByText("illustrative", { selector: "mark" })).toBeInTheDocument();
    expect(screen.getByText("1 match")).toBeInTheDocument();
  });

  it("exports JSON as a download", async () => {
    mockApi(routes);
    const createObjectURL = vi.fn(() => "blob:test");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    const { user } = renderApp("/r/result-1");
    await user.click(await screen.findByRole("button", { name: "Export" }));
    await user.click(await screen.findByRole("menuitem", { name: "JSON" }));

    expect(createObjectURL).toHaveBeenCalledOnce();
    expect(click).toHaveBeenCalledOnce();
    expect(await screen.findByText("Downloaded example.com-2026-12-01.json")).toBeInTheDocument();
  });

  it("says when a result no longer exists", async () => {
    mockApi({ ...baseRoutes, "GET /results/gone": () => json({ detail: "Result was not found." }, 404) });
    renderApp("/r/gone");
    expect(await screen.findByRole("heading", { name: "This result doesn't exist" })).toBeInTheDocument();
  });
});

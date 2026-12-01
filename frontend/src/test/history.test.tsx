import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { baseRoutes, json, mockApi, resultListPayload, summaryPayload } from "./fixtures";
import { renderApp } from "./render";

describe("history page", () => {
  it("lists results and searches through the API", async () => {
    const api = mockApi({
      ...baseRoutes,
      "GET /results": ({ query }) =>
        json(
          query.get("q") === "docs"
            ? resultListPayload([summaryPayload({ id: "r2", title: "Python docs", url: "https://docs.python.org/" })])
            : resultListPayload([summaryPayload(), summaryPayload({ id: "r2", title: "Python docs" })])
        ),
    });

    const { user } = renderApp("/history");
    expect(await screen.findByRole("link", { name: "Example Domain" })).toHaveAttribute("href", "/r/result-1");

    await user.type(screen.getByLabelText("Search history"), "docs");
    await waitFor(() => expect(window.location.search).toBe("?q=docs"));
    await waitFor(() => expect(screen.queryByRole("link", { name: "Example Domain" })).not.toBeInTheDocument());
    // Matches are highlighted in both the title and the address.
    expect(screen.getAllByText("docs", { selector: "mark" })).toHaveLength(2);
    expect(api.calls.some((call) => call.startsWith("GET /results?q=docs"))).toBe(true);
  });

  it("deletes a result after confirmation", async () => {
    let deleted = false;
    const api = mockApi({
      ...baseRoutes,
      "GET /results": () => json(resultListPayload(deleted ? [] : [summaryPayload()])),
      "DELETE /results/result-1": () => {
        deleted = true;
        return new Response(null, { status: 204 });
      },
    });

    const { user } = renderApp("/history");
    await user.click(await screen.findByRole("button", { name: "Delete Example Domain" }));
    await user.click(screen.getByRole("button", { name: "Delete result" }));

    expect(await screen.findByText("Nothing here yet.")).toBeInTheDocument();
    expect(api.calls).toContain("DELETE /results/result-1");
  });

  it("offers to clear a search with no matches", async () => {
    mockApi({ ...baseRoutes, "GET /results": () => json(resultListPayload([])) });
    renderApp("/history?q=zzz");
    expect(await screen.findByText('No results match "zzz".')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Clear search and filters" })).toBeInTheDocument();
  });
});

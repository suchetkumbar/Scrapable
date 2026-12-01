import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Dataset } from "@/lib/api/types";
import { datasetCsv, datasetJson } from "@/lib/export";
import {
  baseRoutes,
  jobPayload,
  json,
  mockApi,
  quotesDataset,
  recipePayload,
  storedResultPayload,
} from "./fixtures";
import { renderApp } from "./render";

const resultRoutes = { ...baseRoutes, "GET /results/result-1": () => json(storedResultPayload) };

describe("data tab", () => {
  it("opens first and shows detected rows with search", async () => {
    mockApi(resultRoutes);
    const { user } = renderApp("/r/result-1");

    expect(await screen.findByRole("tab", { name: "Data", selected: true })).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Albert Einstein")).toBeInTheDocument();
    expect(within(table).getByText("world")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Search Quote list"), "rowling");
    expect(within(screen.getByRole("table")).queryByText("Albert Einstein")).not.toBeInTheDocument();
    expect(screen.getByText("1 row")).toBeInTheDocument();
  });

  it("turns a detected list into a prefilled recipe", async () => {
    mockApi(resultRoutes);
    const { user } = renderApp("/r/result-1");

    await user.click(await screen.findByRole("button", { name: "Save as recipe" }));

    expect(await screen.findByLabelText("Item selector")).toHaveValue("div.quote");
    expect(screen.getByLabelText("Name")).toHaveValue("Quote list on example.com");
    expect(screen.getByLabelText("Site")).toHaveValue("example.com");
    expect(screen.getByLabelText("Name of field 3")).toHaveValue("Tag");
    expect(screen.getByLabelText("Keep all matches for Tag")).toBeChecked();
    expect(screen.getByLabelText("Page to test on")).toHaveValue("https://example.com/");
  });

  it("explains when a page has no structured data", async () => {
    mockApi({
      ...baseRoutes,
      "GET /results/result-1": () =>
        json({ ...storedResultPayload, result: { ...storedResultPayload.result, datasets: [] } }),
    });
    const { user } = renderApp("/r/result-1");
    await user.click(await screen.findByRole("tab", { name: "Data" }));
    expect(screen.getByText(/No repeated items or embedded data/)).toBeInTheDocument();
  });
});

describe("dataset export", () => {
  const dataset = quotesDataset as unknown as Dataset;

  it("writes CSV with labels and joined lists", () => {
    expect(datasetCsv(dataset).split("\r\n").slice(0, 2)).toEqual([
      "Text,Author,Tag",
      "The world as we have created it,Albert Einstein,change; world",
    ]);
  });

  it("writes JSON keyed by label", () => {
    expect(JSON.parse(datasetJson(dataset))[1]).toEqual({
      Text: "It is our choices",
      Author: "J.K. Rowling",
      Tag: ["abilities"],
    });
  });
});

describe("recipes", () => {
  it("lists saved recipes and templates", async () => {
    mockApi({
      ...baseRoutes,
      "GET /recipes": () => json({ items: [recipePayload()] }),
      "GET /recipes/templates": () =>
        json({
          items: [
            {
              key: "table-rows",
              name: "Table rows",
              description: "Rows of a table",
              itemSelector: "table tbody tr",
              fields: [{ name: "Column 1", selector: "td:nth-child(1)", attribute: "text", multiple: false }],
            },
          ],
        }),
    });
    const { user } = renderApp("/recipes");

    expect(await screen.findByRole("link", { name: "Quotes" })).toHaveAttribute("href", "/recipes/recipe-1");
    expect(screen.getByRole("link", { name: "Scrape with it" })).toHaveAttribute("href", "/?recipe=recipe-1");

    await user.click(await screen.findByRole("button", { name: "Use this template" }));
    expect(await screen.findByLabelText("Item selector")).toHaveValue("table tbody tr");
  });

  it("creates a recipe and shows server validation errors", async () => {
    let attempts = 0;
    const api = mockApi({
      ...baseRoutes,
      "POST /recipes": ({ body }) => {
        attempts += 1;
        if (attempts === 1) return json({ detail: [{ msg: "Field names must be unique" }] }, 422);
        expect(body).toMatchObject({
          name: "Books",
          site: null,
          itemSelector: "article.product_pod",
          fields: [{ name: "Title", selector: "h3 a", attribute: "text", multiple: false }],
        });
        return json(recipePayload({ id: "new-1", name: "Books" }), 201);
      },
      "GET /recipes/new-1": () => json(recipePayload({ id: "new-1", name: "Books" })),
    });
    const { user } = renderApp("/recipes/new");

    await user.type(await screen.findByLabelText("Name"), "Books");
    await user.type(screen.getByLabelText("Item selector"), "article.product_pod");
    await user.type(screen.getByLabelText("Name of field 1"), "Title");
    await user.type(screen.getByLabelText("Selector for Title"), "h3 a");

    await user.click(screen.getByRole("button", { name: "Save recipe" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Field names must be unique");

    await user.click(screen.getByRole("button", { name: "Save recipe" }));
    await waitFor(() => expect(window.location.pathname).toBe("/recipes/new-1"));
    expect(api.calls.filter((call) => call === "POST /recipes")).toHaveLength(2);
  });

  it("tests a recipe as a preview scrape", async () => {
    const preview = {
      ...storedResultPayload.result,
      datasets: [
        {
          ...quotesDataset,
          key: "recipe",
          label: "Quotes",
          source: "recipe",
          errors: ['The selector for "Broken" is not valid CSS.'],
        },
      ],
    };
    mockApi({
      ...baseRoutes,
      "GET /recipes/recipe-1": () => json(recipePayload()),
      "POST /scrape/jobs": ({ body }) => {
        expect(body).toMatchObject({
          url: "https://example.com/",
          preview: true,
          detectLists: false,
          recipe: { itemSelector: "div.quote" },
        });
        return json(jobPayload("queued"), 202);
      },
      "GET /scrape/jobs/job-123": () => json(jobPayload("completed", { result: preview })),
    });
    const { user } = renderApp("/recipes/recipe-1");

    await user.click(await screen.findByRole("button", { name: "Test recipe" }));

    expect(await screen.findByText("Matched 2 items.")).toBeInTheDocument();
    expect(screen.getByText("Albert Einstein")).toBeInTheDocument();
    expect(screen.getByText('The selector for "Broken" is not valid CSS.')).toBeInTheDocument();
  });
});

describe("scrape form recipes", () => {
  it("suggests a recipe for the site and sends it with the scrape", async () => {
    const api = mockApi({
      ...baseRoutes,
      "GET /recipes": () => json({ items: [recipePayload()] }),
      "POST /scrape/jobs": ({ body }) => {
        expect(body).toMatchObject({ url: "https://www.example.com/quotes", recipeId: "recipe-1" });
        return json(jobPayload("queued"), 202);
      },
      "GET /scrape/jobs/job-123": () => json(jobPayload("running")),
    });
    const { user } = renderApp("/");

    await user.type(await screen.findByLabelText("Page address"), "www.example.com/quotes");
    await user.click(await screen.findByRole("button", { name: 'Use your "Quotes" recipe for this site' }));
    expect(screen.getByLabelText("Extract with")).toHaveValue("recipe-1");

    await user.click(screen.getByRole("button", { name: "Scrape" }));
    await waitFor(() => expect(api.calls).toContain("POST /scrape/jobs"));
  });

  it("preselects a recipe from the address bar", async () => {
    mockApi({ ...baseRoutes, "GET /recipes": () => json({ items: [recipePayload()] }) });
    renderApp("/?recipe=recipe-1");
    await waitFor(() => expect(screen.getByLabelText("Extract with")).toHaveValue("recipe-1"));
  });
});

vi.setConfig({ testTimeout: 10000 });

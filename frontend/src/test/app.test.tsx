import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { baseRoutes, json, mockApi } from "./fixtures";
import { renderApp } from "./render";

describe("App shell", () => {
  it("renders the home page and reports the API as ready", async () => {
    mockApi(baseRoutes);
    renderApp("/");

    expect(await screen.findByRole("heading", { level: 1, name: "Paste a page address" })).toBeInTheDocument();
    expect(screen.getByLabelText("Page address")).toBeInTheDocument();
    expect(await screen.findByLabelText(/Scrapable API: Ready/)).toBeInTheDocument();
    expect(screen.queryByText(/phase \d/i)).not.toBeInTheDocument();
  });

  it("shows the API as offline when health fails", async () => {
    mockApi({ ...baseRoutes, "GET /system/health": () => json({ detail: "down" }, 503) });
    renderApp("/");
    expect(await screen.findByLabelText(/Scrapable API: Offline/, undefined, { timeout: 3000 })).toBeInTheDocument();
  });

  it("offers example sites when history is empty", async () => {
    mockApi(baseRoutes);
    renderApp("/");
    expect(await screen.findByText("Nothing scraped yet.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "quotes.toscrape.com/" })).toHaveAttribute(
      "href",
      "/?url=https%3A%2F%2Fquotes.toscrape.com%2F"
    );
  });

  it("has a not-found page", async () => {
    mockApi(baseRoutes);
    renderApp("/nope");
    expect(screen.getByRole("heading", { name: "This page doesn't exist" })).toBeInTheDocument();
  });
});

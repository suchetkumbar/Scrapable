import { describe, expect, it } from "vitest";

import type { ScrapeResult } from "@/lib/api/types";
import { exportFileName, linksCsv, toCsv, toMarkdown } from "@/lib/export";
import { storedResultPayload } from "./fixtures";

const result = storedResultPayload.result as unknown as ScrapeResult;

describe("CSV export", () => {
  it("quotes cells that need it", () => {
    expect(toCsv([["a", 'he said "hi"', "x,y", "line\nbreak", null]])).toBe(
      'a,"he said ""hi""","x,y","line\nbreak",\r\n'
    );
  });

  it("neutralises spreadsheet formulas but keeps numbers", () => {
    expect(toCsv([["=HYPERLINK(1)", "+1+1", "@SUM", "-3.50", "-cmd"]])).toBe("'=HYPERLINK(1),'+1+1,'@SUM,-3.50,'-cmd\r\n");
  });

  it("exports links with a header row", () => {
    expect(linksCsv(result).split("\r\n")[0]).toBe("text,url");
    expect(linksCsv(result)).toContain("About us,https://example.com/about");
  });
});

describe("Markdown export", () => {
  it("includes the title, tables and escaped links", () => {
    const markdown = toMarkdown(result);
    expect(markdown.startsWith("# Example Domain\n")).toBe(true);
    expect(markdown).toContain("## Prices");
    expect(markdown).toContain("| Item | Price |");
    expect(markdown).toContain("- [About us](<https://example.com/about>)");
  });
});

it("names files after the site and date", () => {
  expect(exportFileName(result, "links", "csv")).toBe("example.com-2026-12-01-links.csv");
  expect(exportFileName(result, "", "json")).toBe("example.com-2026-12-01.json");
});

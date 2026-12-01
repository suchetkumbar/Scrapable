import type { Dataset, DatasetValue, ScrapeResult, ScrapedTable } from "@/lib/api/types";
import { hostname } from "@/lib/format";

/** RFC 4180 CSV. Cells that could be read as spreadsheet formulas are prefixed with a quote. */
export function toCsv(rows: ReadonlyArray<ReadonlyArray<string | number | null | undefined>>): string {
  return rows.map((row) => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
}

function csvCell(value: string | number | null | undefined): string {
  let text = value == null ? "" : String(value);
  // Neutralise spreadsheet formulas (OWASP CSV injection), but leave plain numbers like "-3.5" alone.
  if (/^[=+\-@\t\r]/.test(text) && !/^[-+]?\d[\d,.]*$/.test(text)) text = `'${text}`;
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export const linksCsv = (result: ScrapeResult) =>
  toCsv([["text", "url"], ...result.links.map((link) => [link.text, link.href])]);

export const imagesCsv = (result: ScrapeResult) =>
  toCsv([["alt", "src"], ...result.images.map((image) => [image.alt, image.src])]);

export const contentCsv = (result: ScrapeResult) =>
  toCsv([
    ["type", "text"],
    ...result.headings.map((text) => ["heading", text]),
    ...result.paragraphs.map((text) => ["paragraph", text]),
  ]);

export const tableCsv = (table: ScrapedTable) => toCsv(table.rows);

export const toJson = (result: ScrapeResult) => `${JSON.stringify(result, null, 2)}\n`;

export function toMarkdown(result: ScrapeResult): string {
  const lines: string[] = [`# ${escapeMd(result.title)}`, "", `<${result.finalUrl}>`, ""];
  if (result.description) lines.push(`> ${escapeMd(result.description)}`, "");
  lines.push(
    `- Category: ${result.classification.label} (${Math.round(result.classification.confidence * 100)}% confidence)`,
    `- Pages scraped: ${result.pagination.pagesScraped}`,
    `- Scraped at: ${result.scrapedAt}`,
    ""
  );

  if (result.headings.length) {
    lines.push("## Headings", "", ...result.headings.map((text) => `- ${escapeMd(text)}`), "");
  }
  if (result.paragraphs.length) {
    lines.push("## Text", "", ...result.paragraphs.flatMap((text) => [escapeMd(text), ""]));
  }
  result.tables.forEach((table, index) => {
    lines.push(`## ${escapeMd(table.caption || `Table ${index + 1}`)}`, "", ...markdownTable(table.rows), "");
  });
  if (result.links.length) {
    lines.push("## Links", "", ...result.links.map((link) => `- [${escapeMd(link.text || link.href)}](<${link.href}>)`), "");
  }
  return lines.join("\n");
}

function markdownTable(rows: string[][]): string[] {
  const width = Math.max(...rows.map((row) => row.length), 1);
  const pad = (row: string[]) => Array.from({ length: width }, (_, i) => escapeMd(row[i] ?? "").replace(/\|/g, "\\|"));
  const [head = [], ...body] = rows;
  return [`| ${pad(head).join(" | ")} |`, `|${" --- |".repeat(width)}`, ...body.map((row) => `| ${pad(row).join(" | ")} |`)];
}

function escapeMd(text: string): string {
  return text.replace(/([\\`*_[\]<>#])/g, "\\$1").replace(/\s+/g, " ").trim();
}

export function exportFileName(result: ScrapeResult, suffix: string, extension: string): string {
  const site = hostname(result.finalUrl).replace(/[^a-z0-9.-]+/gi, "-");
  const date = result.scrapedAt.slice(0, 10);
  return `${site}-${date}${suffix ? `-${suffix}` : ""}.${extension}`;
}

export function downloadText(fileName: string, content: string, mimeType: string): void {
  // A BOM makes spreadsheet apps read UTF-8 CSV correctly.
  const body = mimeType.startsWith("text/csv") ? `\uFEFF${content}` : content;
  const url = URL.createObjectURL(new Blob([body], { type: mimeType }));
  const anchor = Object.assign(document.createElement("a"), { href: url, download: fileName });
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

const cellText = (value: DatasetValue) => (Array.isArray(value) ? value.join("; ") : (value ?? ""));

/** One row per item; lists become "a; b; c" so every value fits in one spreadsheet cell. */
export const datasetCsv = (dataset: Dataset) =>
  toCsv([
    dataset.columns.map((column) => column.label),
    ...dataset.rows.map((row) => dataset.columns.map((column) => cellText(row[column.key] ?? null))),
  ]);

/** Rows as objects keyed by column label, the shape most tools expect. */
export const datasetJson = (dataset: Dataset) =>
  `${JSON.stringify(
    dataset.rows.map((row) => Object.fromEntries(dataset.columns.map((column) => [column.label, row[column.key] ?? null]))),
    null,
    2
  )}\n`;

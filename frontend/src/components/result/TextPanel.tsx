import { useMemo, useState } from "react";

import { Highlight } from "@/components/Highlight";
import { Empty, SearchField, Toolbar } from "@/components/result/shared";
import { matches, useIncremental } from "@/lib/list";
import type { ScrapeResult } from "@/lib/api/types";
import { plural } from "@/lib/format";

type Block = { kind: "heading" | "paragraph"; text: string };

export function TextPanel({ result }: { result: ScrapeResult }) {
  const [query, setQuery] = useState("");
  const blocks = useMemo<Block[]>(
    () => [
      ...result.headings.map((text) => ({ kind: "heading" as const, text })),
      ...result.paragraphs.map((text) => ({ kind: "paragraph" as const, text })),
    ],
    [result]
  );
  const filtered = useMemo(
    () => (query.trim() ? blocks.filter((block) => matches(block.text, query)) : blocks),
    [blocks, query]
  );
  const { visible, more } = useIncremental(filtered, 60);

  if (!blocks.length) return <Empty>No headings or paragraphs were found on this page.</Empty>;

  const summary = query.trim()
    ? plural(filtered.length, "match", "matches")
    : `${plural(result.headings.length, "heading")}, ${plural(result.paragraphs.length, "paragraph")}`;

  return (
    <div>
      <Toolbar>
        <SearchField label="Search text" value={query} onChange={setQuery} />
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {summary}
        </p>
      </Toolbar>
      {filtered.length === 0 ? (
        <Empty>Nothing in the text matches "{query}".</Empty>
      ) : (
        <div className="max-w-prose space-y-4">
          {visible.map((block, index) =>
            block.kind === "heading" ? (
              <h3 key={index} className="pt-2 text-lg font-bold tracking-tight">
                <Highlight text={block.text} query={query} />
              </h3>
            ) : (
              <p key={index} className="leading-relaxed">
                <Highlight text={block.text} query={query} />
              </p>
            )
          )}
          {more}
        </div>
      )}
    </div>
  );
}

import { useMemo, useState } from "react";

import { Highlight } from "@/components/Highlight";
import { Empty, SearchField, Toolbar } from "@/components/result/shared";
import { matches } from "@/lib/list";
import type { ScrapeResult } from "@/lib/api/types";

export function MetadataPanel({ result }: { result: ScrapeResult }) {
  const [query, setQuery] = useState("");
  const filtered = useMemo(
    () => result.meta.filter((item) => !query.trim() || matches(item.key, query) || matches(item.value, query)),
    [result, query]
  );

  return (
    <div>
      <Toolbar>
        <SearchField label="Search metadata" value={query} onChange={setQuery} />
      </Toolbar>
      {filtered.length === 0 ? (
        <Empty>No metadata matches "{query}".</Empty>
      ) : (
        <dl className="divide-y rounded-lg border bg-card">
          {filtered.map((item, index) => (
            <div key={`${item.key}-${index}`} className="grid gap-1 px-4 py-2.5 sm:grid-cols-[16rem_1fr] sm:gap-4">
              <dt className="font-mono text-xs text-muted-foreground sm:pt-0.5">
                <Highlight text={item.key} query={query} />
              </dt>
              <dd className="break-words text-sm">
                <Highlight text={item.value} query={query} />
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

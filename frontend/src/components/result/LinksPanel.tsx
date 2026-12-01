import { useMemo, useState } from "react";

import { Highlight } from "@/components/Highlight";
import { Empty, SearchField, Toolbar } from "@/components/result/shared";
import { matches, useIncremental } from "@/lib/list";
import { Segmented } from "@/components/ui/segmented";
import type { ScrapeResult } from "@/lib/api/types";
import { isSameSite, plural } from "@/lib/format";

type Scope = "all" | "internal" | "external";

export function LinksPanel({ result }: { result: ScrapeResult }) {
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<Scope>("all");

  const filtered = useMemo(
    () =>
      result.links.filter((link) => {
        const internal = isSameSite(link.href, result.finalUrl);
        if (scope === "internal" && !internal) return false;
        if (scope === "external" && internal) return false;
        return !query.trim() || matches(link.text, query) || matches(link.href, query);
      }),
    [result, query, scope]
  );
  const { visible, more } = useIncremental(filtered, 100);

  if (!result.links.length) return <Empty>No links were found on this page.</Empty>;

  return (
    <div>
      <Toolbar>
        <SearchField label="Search links" value={query} onChange={setQuery} />
        <Segmented
          label="Which links"
          value={scope}
          onChange={setScope}
          options={[
            { value: "all", label: "All" },
            { value: "internal", label: "This site" },
            { value: "external", label: "Other sites" },
          ]}
        />
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {plural(filtered.length, "link")}
        </p>
      </Toolbar>
      {filtered.length === 0 ? (
        <Empty>No links match these filters.</Empty>
      ) : (
        <>
          <div className="overflow-x-auto rounded-lg border bg-card">
            <table className="w-full text-sm">
              <thead className="border-b text-left text-muted-foreground">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Text
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Address
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {visible.map((link, index) => (
                  <tr key={`${link.href}-${index}`} className="align-top">
                    <td className="max-w-[18rem] px-4 py-2.5">
                      <Highlight text={link.text} query={query} />
                    </td>
                    <td className="px-4 py-2.5">
                      <a
                        href={link.href}
                        target="_blank"
                        rel="noreferrer noopener"
                        className="break-all font-mono text-xs text-primary hover:underline"
                      >
                        <Highlight text={link.href} query={query} />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {more}
        </>
      )}
    </div>
  );
}

import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { ResultRows } from "@/components/history/ResultRows";
import { SearchField } from "@/components/result/shared";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import type { ResultSummary } from "@/lib/api/types";
import { plural } from "@/lib/format";
import { deleteResult, listResults } from "@/lib/scrape";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 25;

export default function HistoryPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const category = params.get("category") ?? "";
  const [draft, setDraft] = useState(q);
  const queryClient = useQueryClient();

  // Debounce typing into the URL, so searches are shareable and survive reloads.
  useEffect(() => {
    if (draft.trim() === q) return;
    const handle = window.setTimeout(() => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (draft.trim()) next.set("q", draft.trim());
          else next.delete("q");
          return next;
        },
        { replace: true }
      );
    }, 250);
    return () => window.clearTimeout(handle);
  }, [draft, q, setParams]);

  const results = useInfiniteQuery({
    queryKey: ["results", { q, category }],
    queryFn: ({ pageParam }) => listResults({ q, category, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.nextCursor,
    placeholderData: (previous) => previous,
  });

  const remove = useMutation({
    mutationFn: (item: ResultSummary) => deleteResult(item.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["results"] });
      toast.success("Result deleted");
    },
    onError: (error) => toast.error("Couldn't delete the result", { description: error.message }),
  });

  const setCategory = (key: string) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (key) next.set("category", key);
      else next.delete("category");
      return next;
    });

  const first = results.data?.pages[0];
  const items = results.data?.pages.flatMap((page) => page.items) ?? [];
  const filtering = Boolean(q || category);

  return (
    <section className="pt-12">
      <h1 className="text-3xl font-extrabold tracking-tight">History</h1>
      <p className="mt-2 text-muted-foreground">Every page you've scraped, newest first.</p>

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <SearchField
          label="Search history"
          placeholder="Search titles and addresses"
          value={draft}
          onChange={setDraft}
        />
        {first && (
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {plural(first.total, "result")}
          </p>
        )}
      </div>

      {first && first.categories.length > 1 && (
        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Filter by kind of site">
          <CategoryChip active={!category} onClick={() => setCategory("")}>
            All
          </CategoryChip>
          {first.categories.map((item) => (
            <CategoryChip key={item.key} active={category === item.key} onClick={() => setCategory(item.key)}>
              {item.label} <span className="num text-muted-foreground">{item.count}</span>
            </CategoryChip>
          ))}
        </div>
      )}

      <div className="mt-6">
        {results.isError && (
          <p role="alert" className="text-destructive">
            Couldn't load history: {results.error.message}
          </p>
        )}

        {items.length > 0 && <ResultRows items={items} query={q} onDelete={(item) => remove.mutate(item)} />}

        {results.isSuccess && items.length === 0 && (
          <div className="rounded-lg bg-surface p-6">
            {filtering ? (
              <>
                <p className="font-medium">No results match {q ? `"${q}"` : "this filter"}.</p>
                <button
                  type="button"
                  className="mt-2 text-sm text-primary underline-offset-4 hover:underline"
                  onClick={() => {
                    setDraft("");
                    setParams({});
                  }}
                >
                  Clear search and filters
                </button>
              </>
            ) : (
              <>
                <p className="font-medium">Nothing here yet.</p>
                <p className="mt-1 text-sm text-muted-foreground">Results appear here as soon as a scrape finishes.</p>
                <Link to="/" className={cn(buttonClasses("primary"), "mt-4")}>
                  Scrape a page
                </Link>
              </>
            )}
          </div>
        )}

        {results.hasNextPage && (
          <Button
            variant="secondary"
            className="mt-4"
            onClick={() => results.fetchNextPage()}
            disabled={results.isFetchingNextPage}
          >
            {results.isFetchingNextPage ? "Loading" : "Load more"}
          </Button>
        )}
      </div>
    </section>
  );
}

function CategoryChip({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        "rounded-full border px-3 py-1 text-sm transition-colors",
        active
          ? "border-foreground bg-foreground text-background [&_span]:text-background/70"
          : "border-input bg-card hover:bg-surface"
      )}
    >
      {children}
    </button>
  );
}

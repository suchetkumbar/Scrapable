import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { ResultRows } from "@/components/history/ResultRows";
import { ActiveJobs } from "@/components/scrape/ActiveJobs";
import { ScrapeForm } from "@/components/scrape/ScrapeForm";
import { useStartScrape } from "@/hooks/use-start-scrape";
import { listRecipes } from "@/lib/recipes";
import { listResults } from "@/lib/scrape";

// Sites built for scraping practice, so first-time users have something safe to try.
const EXAMPLES = ["https://quotes.toscrape.com/", "https://books.toscrape.com/"];

export default function HomePage() {
  const [params] = useSearchParams();
  const start = useStartScrape();
  const recent = useQuery({ queryKey: ["results", { limit: 5 }], queryFn: () => listResults({ limit: 5 }) });
  const recipes = useQuery({ queryKey: ["recipes"], queryFn: listRecipes });
  const [recipeId, setRecipeId] = useState(params.get("recipe") ?? "");

  return (
    <>
      <section className="pt-14 sm:pt-20">
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Paste a page address</h1>
        <p className="mt-3 max-w-prose text-lg text-muted-foreground">
          Scrapable opens it in a real browser, follows its pagination, and hands back the headings, text,
          links, images and tables.
        </p>
        <div className="mt-8">
          <ScrapeForm
            key={params.get("url") ?? ""}
            initialUrl={params.get("url") ?? ""}
            busy={start.isPending}
            error={start.error?.message}
            recipes={recipes.data}
            recipeId={recipeId}
            onRecipeChange={setRecipeId}
            onSubmit={(url, options) => start.mutate({ url, options, recipeId: recipeId || undefined })}
          />
        </div>
      </section>

      <ActiveJobs />

      <section aria-labelledby="recent-heading" className="mt-14">
        <div className="flex items-baseline justify-between">
          <h2 id="recent-heading" className="text-lg font-bold tracking-tight">
            Recent
          </h2>
          {Boolean(recent.data?.total) && (
            <Link to="/history" className="text-sm text-primary underline-offset-4 hover:underline">
              All {recent.data?.total} results
            </Link>
          )}
        </div>

        {recent.data && recent.data.items.length > 0 && (
          <div className="mt-3">
            <ResultRows items={recent.data.items} />
          </div>
        )}

        {recent.data?.items.length === 0 && (
          <div className="mt-3 rounded-lg bg-surface p-5">
            <p className="font-medium">Nothing scraped yet.</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Try a site made for practising, with pages to follow:
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {EXAMPLES.map((url) => (
                <Link
                  key={url}
                  to={`/?url=${encodeURIComponent(url)}`}
                  className="rounded-md border border-input bg-card px-3 py-1.5 font-mono text-sm hover:bg-background"
                >
                  {url.replace(/^https:\/\//, "")}
                </Link>
              ))}
            </div>
          </div>
        )}

        {recent.isError && (
          <p className="mt-3 text-sm text-muted-foreground">History is unavailable while the API is offline.</p>
        )}
      </section>
    </>
  );
}

import { useCallback, useEffect, useRef, useState } from "react";

import { followJob } from "@/lib/api/job-stream";
import type { Dataset, RecipeField, ScrapeJobStatus } from "@/lib/api/types";
import { getScrapeJob, startScrapeJob } from "@/lib/scrape";

interface RecipeUnderTest {
  name: string;
  itemSelector: string;
  fields: RecipeField[];
}

/** Runs a recipe against one page as a preview scrape (kept out of history) and returns its rows. */
export function useRecipeTest() {
  const [status, setStatus] = useState<ScrapeJobStatus | null>(null);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const run = useCallback(async (url: string, recipe: RecipeUnderTest) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setRunning(true);
    setError(null);
    setDataset(null);
    setStatus(null);

    try {
      const job = await startScrapeJob({
        url,
        paginationMode: "current",
        pageLimit: 1,
        enableInfiniteScroll: false,
        detectLists: false,
        preview: true,
        recipe: { name: recipe.name || "Recipe", itemSelector: recipe.itemSelector, fields: recipe.fields },
      });
      setStatus(job);
      const final = await followJob(job.jobId, { onStatus: setStatus, signal: controller.signal });
      if (final.state !== "completed") {
        throw new Error(final.error || (final.state === "cancelled" ? "The test was cancelled." : "The test failed."));
      }
      const complete = final.result ? final : await getScrapeJob(job.jobId, { signal: controller.signal });
      const found = complete.result?.datasets?.find((item) => item.source === "recipe");
      if (!found) throw new Error("The test finished without recipe output.");
      setDataset(found);
    } catch (caught) {
      if (controller.signal.aborted) return;
      setError(caught instanceof Error ? caught.message : "The test failed.");
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setRunning(false);
      }
    }
  }, []);

  return { status, dataset, error, running, run };
}

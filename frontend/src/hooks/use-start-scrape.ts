import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import type { ScrapeOptions } from "@/hooks/use-scrape-options";
import { startScrapeJob } from "@/lib/scrape";

/** Submits a scrape and moves to its live job page. */
export function useStartScrape() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ url, options }: { url: string; options: ScrapeOptions }) => startScrapeJob({ url, ...options }),
    onSuccess: (job) => {
      void queryClient.invalidateQueries({ queryKey: ["active-jobs"] });
      navigate(`/jobs/${job.jobId}`);
    },
  });
}

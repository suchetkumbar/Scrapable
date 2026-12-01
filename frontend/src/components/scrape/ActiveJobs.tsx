import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { hostname } from "@/lib/format";
import { listActiveJobs } from "@/lib/scrape";

/** Scrapes still queued or running, so people can get back to them after navigating away. */
export function ActiveJobs() {
  const { data } = useQuery({
    queryKey: ["active-jobs"],
    queryFn: listActiveJobs,
    refetchInterval: (query) => (query.state.data?.items.length ? 2000 : false),
  });

  const jobs = data?.items ?? [];
  if (!jobs.length) return null;

  return (
    <section aria-labelledby="active-heading" className="mt-14">
      <h2 id="active-heading" className="text-lg font-bold tracking-tight">
        In progress
      </h2>
      <ul className="mt-3 divide-y rounded-lg border bg-card">
        {jobs.map((job) => (
          <li key={job.jobId}>
            <Link
              to={`/jobs/${job.jobId}`}
              className="flex items-center gap-4 px-4 py-3 transition-colors hover:bg-surface"
            >
              <span className="min-w-0 flex-1 truncate font-mono text-sm">{hostname(job.url)}</span>
              <span className="hidden text-sm text-muted-foreground sm:inline">{job.stage}</span>
              <span className="num w-12 text-right text-sm font-medium">
                {job.state === "queued" ? "Queued" : `${job.progress}%`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

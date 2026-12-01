import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { ProgressSweep } from "@/components/scrape/ProgressSweep";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import { useJobFollow } from "@/hooks/use-job-follow";
import { cancelScrapeJob } from "@/lib/scrape";
import { EmptyPage } from "@/pages/NotFound";

export default function JobPage() {
  const { jobId = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { status, error } = useJobFollow(jobId);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    if (status?.state === "completed" && status.resultId) {
      void queryClient.invalidateQueries({ queryKey: ["results"] });
      void queryClient.invalidateQueries({ queryKey: ["active-jobs"] });
      navigate(`/r/${status.resultId}`, { replace: true });
    }
  }, [status, navigate, queryClient]);

  if (error?.kind === "not-found") {
    return <EmptyPage title="This scrape doesn't exist" body="It may have been deleted, or the link is incomplete." />;
  }

  const cancel = async () => {
    setCancelling(true);
    try {
      await cancelScrapeJob(jobId);
    } catch (caught) {
      toast.error("Couldn't cancel the scrape", { description: caught instanceof Error ? caught.message : undefined });
    } finally {
      setCancelling(false);
    }
  };

  const retryLink = status ? `/?url=${encodeURIComponent(status.url)}` : "/";
  const active = !status || status.state === "queued" || status.state === "running";

  return (
    <section className="pt-14 sm:pt-20">
      <p className="text-muted-foreground">{active ? "Scraping" : status?.state === "failed" ? "Couldn't scrape" : "Stopped"}</p>
      <h1 className="mt-1 break-all font-mono text-xl font-medium sm:text-2xl">{status?.url ?? "..."}</h1>

      {active && (
        <>
          <ProgressSweep status={status} className="mt-8 max-w-3xl" />
          <div className="mt-6 flex gap-2">
            <Button variant="secondary" onClick={cancel} disabled={!status || cancelling || status.stage === "Cancelling scrape..."}>
              {cancelling ? "Cancelling" : "Cancel scrape"}
            </Button>
          </div>
          <p className="mt-6 max-w-prose text-sm text-muted-foreground">
            You can leave this page. The scrape keeps running and shows up under In progress.
          </p>
        </>
      )}

      {status?.state === "failed" && (
        <div role="alert" className="mt-8 max-w-3xl rounded-lg border-l-4 border-destructive bg-card p-5">
          <p className="font-semibold">The scrape failed</p>
          <p className="mt-1 text-muted-foreground">{status.error}</p>
        </div>
      )}

      {status?.state === "cancelled" && <p className="mt-8 text-muted-foreground">You cancelled this scrape before it finished.</p>}

      {error?.kind === "error" && (
        <p role="alert" className="mt-8 text-destructive">
          {error.message}
        </p>
      )}

      {!active && (
        <div className="mt-6 flex gap-2">
          <Link to={retryLink} className={buttonClasses("primary")}>
            Try again
          </Link>
          <Link to="/" className={buttonClasses("secondary")}>
            New scrape
          </Link>
        </div>
      )}
    </section>
  );
}

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { cn } from "@/lib/utils";

export function BackendStatus() {
  const health = useBackendHealth();

  const state = health.isPending
    ? { label: "Connecting", tone: "bg-muted-foreground", detail: "Checking the Scrapable API..." }
    : health.isError
      ? { label: "Offline", tone: "bg-destructive", detail: "The Scrapable API isn't reachable. Start the backend and reload." }
      : !health.data.browser.installed
        ? { label: "No browser", tone: "bg-mark", detail: "The scraping browser isn't installed. Run npm run setup:playwright." }
        : {
            label: "Ready",
            tone: "bg-success",
            detail: `${health.data.capacity.runningJobs} running, ${health.data.capacity.queuedJobs} queued, up to ${health.data.capacity.maxConcurrentJobs} at once.`,
          };

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-muted-foreground"
          aria-label={`Scrapable API: ${state.label}. ${state.detail}`}
        >
          <span className={cn("size-2 rounded-full", state.tone)} aria-hidden="true" />
          <span className="hidden sm:inline">{state.label}</span>
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">{state.detail}</TooltipContent>
    </Tooltip>
  );
}

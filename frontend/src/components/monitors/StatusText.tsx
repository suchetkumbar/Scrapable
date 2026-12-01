import type { monitorStatus } from "@/lib/monitors";
import { cn } from "@/lib/utils";

export function StatusText({ tone, children }: { tone: ReturnType<typeof monitorStatus>["tone"]; children: string }) {
  return (
    <span
      className={cn(
        tone === "changed" && "mark font-medium",
        tone === "failed" && "font-medium text-destructive",
        (tone === "paused" || tone === "new") && "text-muted-foreground"
      )}
    >
      {children}
    </span>
  );
}

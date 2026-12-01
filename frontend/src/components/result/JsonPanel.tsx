import { Check, Copy } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import type { ScrapeResult } from "@/lib/api/types";
import { toJson } from "@/lib/export";

export function JsonPanel({ result }: { result: ScrapeResult }) {
  const json = useMemo(() => toJson(result), [result]);
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(json);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("Couldn't copy to the clipboard");
    }
  };

  return (
    <div>
      <div className="mb-3 flex justify-end">
        <Button variant="secondary" size="sm" onClick={copy}>
          {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
          {copied ? "Copied" : "Copy JSON"}
        </Button>
      </div>
      <pre className="max-h-[70vh] overflow-auto rounded-lg border bg-card p-4 font-mono text-xs leading-relaxed">
        {json}
      </pre>
    </div>
  );
}

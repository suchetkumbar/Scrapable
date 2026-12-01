import { motion } from "framer-motion";
import { Loader2, X } from "lucide-react";
import type { FC } from "react";

interface Props {
  progress: number;
  stage: string;
  steps?: string[];
  pagesCompleted?: number;
  pagesTarget?: number;
  modeLabel?: string;
  onCancel?: () => void;
  cancelling?: boolean;
}

const DEFAULT_STEPS = ["Fetching", "Parsing", "Structuring", "Finalizing"];

const ScrapeProgress: FC<Props> = ({
  progress,
  stage,
  steps = DEFAULT_STEPS,
  pagesCompleted,
  pagesTarget,
  modeLabel,
  onCancel,
  cancelling = false,
}) => (
  <motion.div
    initial={{ opacity: 0, height: 0 }}
    animate={{ opacity: 1, height: "auto" }}
    exit={{ opacity: 0, height: 0 }}
    className="w-full max-w-2xl mx-auto mt-6"
  >
    <div className="glass rounded-xl p-5" role="status" aria-live="polite">
      <div className="flex flex-wrap justify-between gap-3 text-sm mb-3">
        <div>
          <span className="text-muted-foreground">{stage}</span>
          {(pagesTarget || modeLabel) && (
            <p className="text-xs text-muted-foreground mt-1">
              {modeLabel ? `${modeLabel}` : ""}
              {modeLabel && pagesTarget ? " · " : ""}
              {pagesTarget ? `${pagesCompleted ?? 0}/${pagesTarget} pages` : ""}
            </p>
          )}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-primary font-mono">{progress}%</span>
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              disabled={cancelling}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border/60 px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground hover:border-destructive/60 transition-colors disabled:opacity-50"
            >
              {cancelling ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <X className="w-3.5 h-3.5" />}
              {cancelling ? "Cancelling" : "Cancel"}
            </button>
          )}
        </div>
      </div>
      <div
        className="h-2 bg-secondary rounded-full overflow-hidden"
        role="progressbar"
        aria-label="Scrape progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
      >
        <motion.div
          className="h-full bg-gradient-to-r from-primary to-glow-blue rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${progress}%` }}
          transition={{ duration: 0.3 }}
        />
      </div>
      <div className="flex gap-4 mt-3 flex-wrap">
        {steps.map((item, index) => {
          const threshold = (index / steps.length) * 100;
          const active = progress > threshold;

          return (
            <div key={item} className="flex items-center gap-1.5 text-xs">
              <div className={`w-2 h-2 rounded-full ${active ? "bg-primary" : "bg-secondary"}`} />
              <span className={active ? "text-foreground" : "text-muted-foreground"}>{item}</span>
            </div>
          );
        })}
      </div>
    </div>
  </motion.div>
);

export default ScrapeProgress;

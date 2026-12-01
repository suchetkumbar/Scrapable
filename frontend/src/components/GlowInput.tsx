import { useState, type FC, type FormEvent } from "react";
import { motion } from "framer-motion";
import { Search, Globe, Loader2 } from "lucide-react";

interface Props {
  onSubmit: (url: string) => void;
  loading?: boolean;
  placeholder?: string;
  buttonLabel?: string;
  loadingLabel?: string;
  onInvalid?: (value: string) => void;
}

const GlowInput: FC<Props> = ({
  onSubmit,
  loading,
  placeholder = "Paste any URL to start scraping...",
  buttonLabel = "Scrape",
  loadingLabel = "Working...",
  onInvalid,
}) => {
  const [v, setV] = useState("");
  const [focused, setFocused] = useState(false);

  const submit = () => {
    if (!v.trim() || loading) return;
    let url = v.trim();
    if (!/^https?:\/\//i.test(url)) url = "https://" + url;
    try {
      const parsed = new URL(url);
      if (!parsed.hostname.includes(".")) throw new Error("Hostname has no domain suffix");
      onSubmit(parsed.href);
    } catch {
      onInvalid?.(v.trim());
    }
  };


  return (
    <motion.div
      className={`relative w-full max-w-2xl mx-auto rounded-2xl transition-all duration-500 ${focused ? "glow-border-active" : "glow-border"}`}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6 }}
    >
      <form
        className="glass-strong rounded-2xl flex items-center gap-3 px-5 py-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          submit();
        }}
      >
        <Globe className="w-5 h-5 text-primary shrink-0" aria-hidden="true" />
        <input
          type="text"
          inputMode="url"
          autoComplete="url"
          spellCheck={false}
          aria-label="URL to scrape"
          value={v}
          onChange={(e) => setV(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          placeholder={placeholder}
          className="flex-1 bg-transparent outline-none text-foreground placeholder:text-muted-foreground text-lg"
          disabled={loading}
        />
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          type="submit"
          disabled={loading || !v.trim()}
          className="bg-primary text-primary-foreground px-5 py-2.5 rounded-xl font-medium text-sm disabled:opacity-40 flex items-center gap-2"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          {loading ? loadingLabel : buttonLabel}
        </motion.button>
      </form>
    </motion.div>
  );
};

export default GlowInput;

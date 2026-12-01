import { ImageOff } from "lucide-react";
import { useMemo, useState } from "react";

import { Empty, SearchField, Toolbar } from "@/components/result/shared";
import { matches, useIncremental } from "@/lib/list";
import type { ScrapeResult, ScrapedImage } from "@/lib/api/types";
import { plural } from "@/lib/format";

export function ImagesPanel({ result }: { result: ScrapeResult }) {
  const [query, setQuery] = useState("");
  const filtered = useMemo(
    () => result.images.filter((image) => !query.trim() || matches(image.alt, query) || matches(image.src, query)),
    [result, query]
  );
  const { visible, more } = useIncremental(filtered, 48);

  if (!result.images.length) return <Empty>No images were found on this page.</Empty>;

  return (
    <div>
      <Toolbar>
        <SearchField
          label="Search images"
          placeholder="Search alt text or address"
          value={query}
          onChange={setQuery}
        />
        <p className="text-sm text-muted-foreground">
          {plural(filtered.length, "image")}. Previews load from the original site.
        </p>
      </Toolbar>
      {filtered.length === 0 ? (
        <Empty>No images match "{query}".</Empty>
      ) : (
        <>
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {visible.map((image, index) => (
              <ImageTile key={`${image.src}-${index}`} image={image} />
            ))}
          </ul>
          {more}
        </>
      )}
    </div>
  );
}

function ImageTile({ image }: { image: ScrapedImage }) {
  const [broken, setBroken] = useState(false);
  return (
    <li className="overflow-hidden rounded-lg border bg-card">
      <a href={image.src} target="_blank" rel="noreferrer noopener" className="block">
        <div className="flex aspect-[4/3] items-center justify-center bg-surface">
          {broken ? (
            <ImageOff className="size-6 text-muted-foreground" aria-label="Preview unavailable" />
          ) : (
            <img
              src={image.src}
              alt={image.alt}
              loading="lazy"
              decoding="async"
              referrerPolicy="no-referrer"
              onError={() => setBroken(true)}
              className="max-h-full max-w-full object-contain"
            />
          )}
        </div>
      </a>
      <p className="truncate px-3 py-2 text-xs text-muted-foreground" title={image.alt || image.src}>
        {image.alt || <span className="italic">No alt text</span>}
      </p>
    </li>
  );
}

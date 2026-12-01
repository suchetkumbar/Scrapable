import { Download } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { ScrapeResult } from "@/lib/api/types";
import { contentCsv, downloadText, exportFileName, imagesCsv, linksCsv, toJson, toMarkdown } from "@/lib/export";

const CSV = "text/csv;charset=utf-8";

export function ExportMenu({ result }: { result: ScrapeResult }) {
  const save = (suffix: string, extension: string, mime: string, content: string) => {
    const name = exportFileName(result, suffix, extension);
    downloadText(name, content, mime);
    toast.success(`Downloaded ${name}`);
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button>
          <Download aria-hidden="true" />
          Export
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        <DropdownMenuLabel>Everything</DropdownMenuLabel>
        <DropdownMenuItem onSelect={() => save("", "json", "application/json", toJson(result))}>JSON</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => save("", "md", "text/markdown;charset=utf-8", toMarkdown(result))}>
          Markdown
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Spreadsheet (CSV)</DropdownMenuLabel>
        <DropdownMenuItem
          disabled={!result.headings.length && !result.paragraphs.length}
          onSelect={() => save("text", "csv", CSV, contentCsv(result))}
        >
          Text
        </DropdownMenuItem>
        <DropdownMenuItem disabled={!result.links.length} onSelect={() => save("links", "csv", CSV, linksCsv(result))}>
          Links
        </DropdownMenuItem>
        <DropdownMenuItem
          disabled={!result.images.length}
          onSelect={() => save("images", "csv", CSV, imagesCsv(result))}
        >
          Images
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

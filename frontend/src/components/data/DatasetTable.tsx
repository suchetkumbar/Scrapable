import { Highlight } from "@/components/Highlight";
import type { Dataset, DatasetValue } from "@/lib/api/types";
import { useIncremental } from "@/lib/list";

const isUrl = (value: string) => /^https?:\/\//i.test(value);

/** A scrollable table of dataset rows; long lists grow with "show more". */
export function DatasetTable({ dataset, rows, query = "" }: { dataset: Dataset; rows: Dataset["rows"]; query?: string }) {
  const { visible, more } = useIncremental(rows, 100);

  return (
    <>
      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b bg-surface text-left">
            <tr>
              <th scope="col" className="w-10 px-3 py-2.5 text-right font-medium text-muted-foreground">
                <span className="sr-only">Row</span>#
              </th>
              {dataset.columns.map((column) => (
                <th key={column.key} scope="col" className="whitespace-nowrap px-4 py-2.5 font-semibold">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {visible.map((row, index) => (
              <tr key={index} className="align-top">
                <td className="num px-3 py-2.5 text-right text-xs text-muted-foreground">{index + 1}</td>
                {dataset.columns.map((column) => (
                  <td key={column.key} className="max-w-[22rem] px-4 py-2.5">
                    <Cell value={row[column.key] ?? null} query={query} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {more}
    </>
  );
}

function Cell({ value, query }: { value: DatasetValue; query: string }) {
  if (value === null || value === undefined || (Array.isArray(value) && value.length === 0)) {
    return <span className="text-muted-foreground">-</span>;
  }
  if (Array.isArray(value)) {
    return (
      <ul className="flex flex-wrap gap-1">
        {value.map((item, index) => (
          <li key={index} className="rounded bg-surface px-1.5 py-0.5 text-xs">
            <Value text={item} query={query} />
          </li>
        ))}
      </ul>
    );
  }
  return <Value text={value} query={query} />;
}

function Value({ text, query }: { text: string; query: string }) {
  if (isUrl(text)) {
    return (
      <a
        href={text}
        target="_blank"
        rel="noreferrer noopener"
        className="block truncate font-mono text-xs text-primary hover:underline"
        title={text}
      >
        <Highlight text={text.replace(/^https?:\/\//, "")} query={query} />
      </a>
    );
  }
  return (
    <span className="line-clamp-4">
      <Highlight text={text} query={query} />
    </span>
  );
}

import { Download } from "lucide-react";

import { Empty } from "@/components/result/shared";
import { Button } from "@/components/ui/button";
import type { ScrapeResult } from "@/lib/api/types";
import { downloadText, exportFileName, tableCsv } from "@/lib/export";

export function TablesPanel({ result }: { result: ScrapeResult }) {
  if (!result.tables.length) return <Empty>No tables were found on this page.</Empty>;

  return (
    <div className="space-y-8">
      {result.tables.map((table, index) => {
        const [head = [], ...rows] = table.rows;
        const name = table.caption || `Table ${index + 1}`;
        const download = () =>
          downloadText(exportFileName(result, `table-${index + 1}`, "csv"), tableCsv(table), "text/csv;charset=utf-8");

        return (
          <section key={index} aria-label={name}>
            <div className="mb-3 flex items-center justify-between gap-4">
              <h3 className="font-semibold">{name}</h3>
              <Button variant="secondary" size="sm" onClick={download}>
                <Download aria-hidden="true" />
                Download CSV
              </Button>
            </div>
            <div className="overflow-x-auto rounded-lg border bg-card">
              <table className="w-full text-sm">
                <thead className="border-b bg-surface text-left">
                  <tr>
                    {head.map((cell, cellIndex) => (
                      <th key={cellIndex} scope="col" className="px-4 py-2.5 font-semibold">
                        {cell}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {rows.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {row.map((cell, cellIndex) => (
                        <td key={cellIndex} className="num px-4 py-2.5 align-top">
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}

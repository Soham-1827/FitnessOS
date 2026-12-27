"use client";

import { useQuery } from "@tanstack/react-query";
import { settingsQuery } from "@/lib/api/queries";
import type { IngestResult, IngestStatus, Tone } from "@/lib/api/schema";
import { formatInstantDay, formatTime } from "@/lib/format/date";
import { TONE_TEXT } from "@/lib/format/metric";
import { formatNumber } from "@/lib/format/number";

const STATUS: Record<IngestStatus, { label: string; tone: Tone }> = {
  running: { label: "Running", tone: "neutral" },
  completed: { label: "Done", tone: "good" },
  failed: { label: "Failed", tone: "alert" },
};

const HEAD = "py-2 pl-3 font-normal";

export function BatchTable({ batches }: { batches: IngestResult[] }) {
  const { data: settings } = useQuery(settingsQuery);
  if (batches.length === 0) return <p className="text-small text-label">Nothing imported yet.</p>;
  const timezone = settings?.timezone ?? "UTC";

  return (
    <table className="w-full text-right text-small">
      <caption className="sr-only">Recent imports, newest first</caption>
      <thead className="text-micro text-label">
        <tr>
          <th scope="col" className="py-2 text-left font-normal">When</th>
          <th scope="col" className={HEAD}>New</th>
          <th scope="col" className={HEAD}>Updated</th>
          <th scope="col" className={`${HEAD} hidden sm:table-cell`}>Already here</th>
          <th scope="col" className={HEAD}>Result</th>
        </tr>
      </thead>
      <tbody>
        {batches.map(({ id, kind, status, inserted, updated, duplicates, error, created_at: at }) => (
          <tr key={id} className="border-t border-line align-baseline">
            <th scope="row" className="py-2 text-left font-normal">
              <time dateTime={at} className="num whitespace-nowrap">
                {formatInstantDay(at, timezone)} {formatTime(at, timezone)}
              </time>
              <span className="block text-micro text-label">{kind === "xml" ? "Export file" : "Phone sync"}</span>
            </th>
            <td className="num py-2 pl-3">{formatNumber(inserted)}</td>
            <td className="num py-2 pl-3">{formatNumber(updated)}</td>
            <td className="num hidden py-2 pl-3 sm:table-cell">{formatNumber(duplicates)}</td>
            <td className="py-2 pl-3">
              <span className={TONE_TEXT[STATUS[status].tone]}>{STATUS[status].label}</span>
              {error && <span className="block text-micro text-label">{error}</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

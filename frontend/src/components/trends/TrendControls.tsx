"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { cx } from "@/lib/cx";
import { type Range, RANGES, trendsHref } from "./range";

export function TrendControls({ range, asTable }: { range: Range; asTable: boolean }) {
  const router = useRouter();
  return (
    <div className="mb-8 flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
      <nav aria-label="Range">
        <ul className="flex rounded-control border border-line">
          {RANGES.map((days) => (
            <li key={days} className="border-l border-line first:border-l-0">
              <Link
                href={trendsHref(days, asTable)}
                replace
                scroll={false}
                aria-current={days === range ? "true" : undefined}
                className={cx(
                  "tap flex items-center px-4 text-small transition-colors duration-[120ms]",
                  days === range ? "bg-ink text-bg" : "text-label hover:bg-raised hover:text-ink",
                )}
              >
                <span className="num">{days}</span>&nbsp;days
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-small text-label">
        {!asTable && <Key />}
        <Button variant="quiet" onClick={() => router.replace(trendsHref(range, !asTable), { scroll: false })}>
          {asTable ? "Show charts" : "Show tables"}
        </Button>
      </div>
    </div>
  );
}

/** One key for every chart below. */
function Key() {
  return (
    <ul aria-label="Key" className="flex gap-4 text-micro">
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-3 w-1 bg-mark" /> Day
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-0.5 w-4 bg-ink" /> 7-day average
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="w-4 border-t border-dashed border-label" /> Target
      </li>
    </ul>
  );
}

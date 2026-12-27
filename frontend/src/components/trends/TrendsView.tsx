"use client";

import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/shell/PageHeader";
import { StreakList } from "@/components/today/StreakList";
import { Empty, LoadError } from "@/components/ui/Notice";
import { LoadingNote, RuledSkeleton, Skeleton } from "@/components/ui/Skeleton";
import { trendsQuery } from "@/lib/api/queries";
import type { MetricName, TrendsOut } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { formatDay } from "@/lib/format/date";
import { MetricPanel } from "./MetricPanel";
import { parseRange } from "./range";
import { TrendControls } from "./TrendControls";

/** Recovery and body first, because those drive the plan. Intake and training follow. */
const MAIN: readonly MetricName[] = ["sleep_hours", "hrv", "resting_heart_rate", "steps", "weight_kg", "energy_balance"];
const MORE: readonly MetricName[] = ["calories_in", "protein_g", "water_ml", "active_calories", "training_volume"];

export function TrendsView() {
  const params = useSearchParams();
  const range = parseRange(params.get("days"));
  const asTable = params.get("view") === "table";
  const { data, error, refetch, isPlaceholderData } = useQuery(trendsQuery(range));

  return (
    <>
      <PageHeader title="Trends" detail={data && `${formatDay(data.start)} to ${formatDay(data.end)}`} />
      <TrendControls range={range} asTable={asTable} />
      {!data && error && <LoadError what="trends" error={error} onRetry={() => void refetch()} />}
      {!data && !error && <TrendsSkeleton />}
      {data && (
        <div className={cx("transition-opacity duration-[120ms]", isPlaceholderData && "opacity-50")}>
          <TrendsContent trends={data} asTable={asTable} />
        </div>
      )}
    </>
  );
}

const GRID = "grid gap-x-16 gap-y-10 md:grid-cols-2 lg:gap-y-12";

function TrendsContent({ trends, asTable }: { trends: TrendsOut; asTable: boolean }) {
  const { series, streaks } = trends;
  const pick = (names: readonly MetricName[]) =>
    names.flatMap((name) => series.find(({ metric }) => metric === name) ?? []);
  const isEmpty = series.every(({ points }) => points.every(({ value }) => value === null));

  if (isEmpty) {
    return (
      <Empty title="Nothing recorded in this range">
        Import Apple Health under Events &amp; Goals, or log a few days by hand. Each metric gets a chart once it has data.
      </Empty>
    );
  }

  return (
    <div className="space-y-10 lg:space-y-12">
      <div className={GRID}>
        {pick(MAIN).map((item) => (
          <MetricPanel key={item.metric} series={item} asTable={asTable} />
        ))}
      </div>
      <div className={GRID}>
        {pick(MORE).map((item) => (
          <MetricPanel key={item.metric} series={item} asTable={asTable} />
        ))}
        {streaks.length > 0 && <StreakList streaks={streaks} />}
      </div>
    </div>
  );
}

function TrendsSkeleton() {
  return (
    <div className={GRID}>
      <LoadingNote what="trends" />
      {MAIN.map((metric) => (
        <div key={metric} className="border-t border-line pt-3">
          <Skeleton className="mb-5 h-8 w-32" />
          <Skeleton className="mb-4 h-12 w-48 sm:h-8" />
          <RuledSkeleton className="h-44" />
        </div>
      ))}
    </div>
  );
}

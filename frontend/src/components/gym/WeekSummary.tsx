"use client";

import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { SeriesChart } from "@/components/charts/LazySeriesChart";
import { Empty, LoadError } from "@/components/ui/Notice";
import { Scale } from "@/components/ui/Scale";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { gymSummaryQuery } from "@/lib/api/queries";
import type { GymSummary } from "@/lib/api/schema";
import { NO_DATA } from "@/lib/format/metric";
import { formatNumber } from "@/lib/format/number";

export function WeekSummary({ action }: { action: ReactNode }) {
  const { data, error, refetch } = useQuery(gymSummaryQuery);
  return (
    <Section title="This week" aside={action}>
      {data && <SummaryBody summary={data} />}
      {!data && error && <LoadError what="this week" error={error} onRetry={() => void refetch()} />}
      {!data && !error && (
        <>
          <LoadingNote what="this week" />
          <RuledSkeleton className="h-[30rem] lg:h-60" />
        </>
      )}
    </Section>
  );
}

function SummaryBody({ summary }: { summary: GymSummary }) {
  const { sessions_this_week: sessions, sessions_target: target, load_ratio: ratio, weeks } = summary;
  const isMet = target > 0 && sessions >= target;
  return (
    <div className="grid gap-x-16 gap-y-8 lg:grid-cols-[20rem_minmax(0,1fr)]">
      <dl className="min-w-0 space-y-5">
        <div>
          <dt className="text-small text-label">Sessions</dt>
          <dd>
            <p className="num mb-2 text-small text-label">
              <span className="text-reading text-ink">{sessions}</span> of {target}
              {isMet && <span className="ml-3 font-sans text-good">Target reached</span>}
            </p>
            <Scale
              label="Sessions this week"
              value={sessions}
              max={Math.max(sessions, target, 1)}
              targets={[{ at: target }]}
              tone={isMet ? "good" : "neutral"}
              valueText={`${sessions} of ${target}`}
              size="small"
            />
          </dd>
        </div>
        <Fact label="Volume" value={`${formatNumber(summary.volume_this_week_kg)} kg`} />
        <Fact label="Volume last week" value={`${formatNumber(summary.volume_last_week_kg)} kg`} />
        <Fact
          label="Load, against your 4-week average"
          value={ratio === null ? NO_DATA : `${formatNumber(ratio, 2)}×`}
        />
      </dl>
      <div className="min-w-0">
        <h3 className="mb-3 text-small text-label">Weekly volume, kg</h3>
        {weeks.some(({ volume_kg: volume }) => volume > 0) ? (
          <SeriesChart
            label="Weekly volume"
            mark="bar"
            points={weeks.map(({ week_start: date, volume_kg: value }) => ({ date, value }))}
            format={(value) => `${formatNumber(value)} kg`}
          />
        ) : (
          <Empty title="No lifting recorded yet">Log a workout and each week adds a bar here.</Empty>
        )}
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-t border-line pt-3">
      <dt className="text-small text-label">{label}</dt>
      <dd className="num text-body">{value}</dd>
    </div>
  );
}

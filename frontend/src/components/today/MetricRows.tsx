import Link from "next/link";
import { Delta } from "@/components/ui/Delta";
import { Section } from "@/components/ui/Section";
import type { MetricTrend } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { relativeDay } from "@/lib/format/date";
import { formatMetric, METRICS, NO_DATA } from "@/lib/format/metric";

const COLUMNS = "grid grid-cols-2 gap-x-4 @xl:grid-cols-[minmax(0,1.3fr)_1fr_1fr_1.2fr]";

export function MetricRows({ metrics, today }: { metrics: MetricTrend[]; today: string }) {
  return (
    <Section
      title="Last 7 days"
      aside={
        <Link href="/trends" className="underline-offset-4 hover:text-ink hover:underline">
          See trends
        </Link>
      }
    >
      <div aria-hidden className={cx(COLUMNS, "hidden pb-2 text-micro text-label @xl:grid")}>
        <span />
        <span>Latest</span>
        <span>7-day average</span>
        <span>Against the week before</span>
      </div>
      <ul className="border-b border-line">
        {metrics.map((trend) => (
          <MetricRow key={trend.metric} trend={trend} today={today} />
        ))}
      </ul>
    </Section>
  );
}

function MetricRow({ trend, today }: { trend: MetricTrend; today: string }) {
  const { metric, latest, latest_date: latestDate, avg_7d: average, avg_7d_days: days } = trend;
  const { label, unit } = METRICS[metric];
  return (
    <li className={cx(COLUMNS, "items-baseline gap-y-1 border-t border-line py-3 text-small")}>
      <Link href={`/trends#${metric}`} className="underline-offset-4 hover:underline">
        {label}
      </Link>
      <Cell label="Latest" value={latest} metric={metric} unit={unit}>
        {latest !== null && latestDate && latestDate !== today && relativeDay(latestDate, today)}
      </Cell>
      <Cell label="7-day average" value={average} metric={metric} unit={unit} muted>
        {average !== null && days < 7 && `${days} of 7 days`}
      </Cell>
      <span className="text-right @xl:text-left">
        <span className="sr-only">Against the week before: </span>
        <Delta metric={metric} delta={trend.delta_7d} direction={trend.direction} tone={trend.tone} />
      </span>
    </li>
  );
}

interface CellProps {
  label: string;
  metric: MetricTrend["metric"];
  value: number | null;
  unit: string;
  muted?: boolean;
  children?: React.ReactNode;
}

function Cell({ label, metric, value, unit, muted = false, children }: CellProps) {
  return (
    <span className={cx("min-w-0", !muted && "text-right @xl:text-left")}>
      <span className="sr-only">{label}: </span>
      {value === null ? (
        <span className="text-label">{NO_DATA}</span>
      ) : (
        <span className={cx("num", muted ? "text-label @xl:text-ink" : "text-ink")}>
          {formatMetric(metric, value)}
          {unit && <span className="text-micro text-label"> {unit}</span>}
        </span>
      )}
      {muted && value !== null && <span className="text-micro text-label @xl:hidden"> average</span>}
      {children && <span className="block text-micro text-label">{children}</span>}
    </span>
  );
}

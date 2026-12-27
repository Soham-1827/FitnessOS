import { SeriesChart } from "@/components/charts/LazySeriesChart";
import { Delta } from "@/components/ui/Delta";
import { Section } from "@/components/ui/Section";
import type { MetricSeries } from "@/lib/api/schema";
import { formatDay } from "@/lib/format/date";
import { formatMetric, formatMetricWithUnit, METRICS, NO_DATA } from "@/lib/format/metric";
import { SeriesTable } from "./SeriesTable";

export function MetricPanel({ series, asTable }: { series: MetricSeries; asTable: boolean }) {
  const { metric, points, avg_7d: average, avg_7d_days: days, latest, latest_date: latestDate, target } = series;
  const { label, unit, mark } = METRICS[metric];
  const hasData = points.some(({ value }) => value !== null);

  return (
    <Section
      id={metric}
      title={label}
      aside={<Delta metric={metric} delta={series.delta_7d} direction={series.direction} tone={series.tone} />}
    >
      <p className="num mb-4 flex flex-wrap content-start items-baseline max-sm:min-h-12 justify-between gap-x-6 text-small text-label">
        <span>
          <span className={average === null ? "font-sans text-title" : "text-reading text-ink"}>
            {average === null ? NO_DATA : formatMetric(metric, average)}
          </span>{" "}
          {average !== null && unit}
          <span className="ml-3 font-sans">{days < 7 && days > 0 ? `average, ${days} of 7 days` : "7-day average"}</span>
          {target !== null && (
            <span className="font-sans">
              , target <span className="num">{formatMetric(metric, target)}</span>
            </span>
          )}
        </span>
        {latest !== null && latestDate && (
          <span className="text-micro">
            {formatDay(latestDate)}: <span className="text-ink">{formatMetricWithUnit(metric, latest)}</span>
          </span>
        )}
      </p>
      {!hasData && <p className="h-44 text-small text-label">No readings in this range.</p>}
      {hasData && asTable && <SeriesTable series={series} />}
      {hasData && !asTable && (
        <SeriesChart
          label={label}
          mark={mark}
          points={points.map(({ date, value, avg_7d }) => ({ date, value, average: avg_7d }))}
          target={target}
          format={(value) => formatMetricWithUnit(metric, value)}
        />
      )}
    </Section>
  );
}

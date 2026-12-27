import type { MetricSeries } from "@/lib/api/schema";
import { formatDay } from "@/lib/format/date";
import { formatMetric, METRICS, NO_DATA } from "@/lib/format/metric";

/** The chart's data in full, newest first. */
export function SeriesTable({ series }: { series: MetricSeries }) {
  const { metric, points } = series;
  const { label, unit } = METRICS[metric];
  const show = (value: number | null) =>
    value === null ? <span className="font-sans text-label">{NO_DATA}</span> : formatMetric(metric, value);

  return (
    <div className="h-60 overflow-y-auto" tabIndex={0} role="group" aria-label={`${label} table`}>
      <table className="num w-full text-right text-small">
        <caption className="sr-only">
          {label} by day{unit && `, in ${unit}`}
        </caption>
        <thead className="sticky top-0 bg-bg text-micro text-label">
          <tr>
            <th scope="col" className="pb-2 text-left font-normal">Date</th>
            <th scope="col" className="pb-2 font-normal">Day{unit && `, ${unit}`}</th>
            <th scope="col" className="pb-2 font-normal">7-day average</th>
          </tr>
        </thead>
        <tbody>
          {points.toReversed().map(({ date, value, avg_7d: average }) => (
            <tr key={date} className="border-t border-line">
              <th scope="row" className="py-1.5 text-left font-normal">{formatDay(date)}</th>
              <td className="py-1.5">{show(value)}</td>
              <td className="py-1.5 text-label">{show(average)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

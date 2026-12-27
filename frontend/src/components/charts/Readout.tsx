import { formatDay } from "@/lib/format/date";
import { NO_DATA } from "@/lib/format/metric";
import type { ChartPoint } from "./SeriesChart";

interface ReadoutProps {
  point: ChartPoint;
  format: (value: number) => string;
  target?: number | null;
}

export function Readout({ point, format, target }: ReadoutProps) {
  const { date, value, average } = point;
  return (
    <div className="rounded-control border border-mark bg-surface px-3 py-2 text-small">
      <p className="num text-micro text-label">{formatDay(date)}</p>
      <p className="num text-ink">{value === null ? NO_DATA : format(value)}</p>
      {average !== undefined && average !== null && <Secondary value={format(average)} name="7-day average" />}
      {target !== undefined && target !== null && <Secondary value={format(target)} name="target" />}
    </div>
  );
}

function Secondary({ value, name }: { value: string; name: string }) {
  return (
    <p className="num text-micro text-label">
      {value} <span className="font-sans">{name}</span>
    </p>
  );
}

"use client";

import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatShortDay } from "@/lib/format/date";
import { formatNumber } from "@/lib/format/number";
import { axisTicks } from "./axis";
import { Readout } from "./Readout";

export interface ChartPoint {
  date: string;
  value: number | null;
  average?: number | null;
}

export interface SeriesChartProps {
  /** Read out as the chart's name. */
  label: string;
  points: ChartPoint[];
  /** Totals are bars from zero. Readings are dots on an axis fitted to the data. */
  mark: "bar" | "dot";
  /** Joins the dots, for sessions that are days apart and have no average line. */
  joined?: boolean;
  target?: number | null;
  /** Full text for the readout, with the unit. */
  format: (value: number) => string;
}

const FILL = { width: "100%", height: "100%" } as const;
const HAIRLINE_BAR = 4;
/** Room for "−1,000", the longest tick formatTick can return. */
const AXIS_WIDTH = 54;
const TEXT = { fill: "var(--label)", fontSize: 12, fontFamily: "var(--font-geist-mono)" } as const;
const MARGIN = { top: 8, right: 0, bottom: 0, left: 0 } as const;

/** One neutral pair of weights for every chart: the day in `mark`, the average in `ink`. No hue, one axis. */
export function SeriesChart({ label, points, mark, joined, target, format }: SeriesChartProps) {
  const isBar = mark === "bar";
  const ticks = axisTicks({ values: [...points.flatMap(({ value, average }) => [value, average]), target], fromZero: isBar });
  const isLarge = Math.max(...ticks.map(Math.abs)) >= 10_000;
  const formatTick = (value: number) => (isLarge && value !== 0 ? `${formatNumber(value / 1000, 1)}k` : formatNumber(value, 2));

  return (
    <div role="group" aria-label={`${label} chart`} className="h-44">
      <ComposedChart responsive data={points} margin={MARGIN} style={FILL}>
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis
          dataKey="date"
          tick={<DateTick />}
          tickLine={false}
          axisLine={false}
          interval="preserveStartEnd"
          minTickGap={40}
          height={28}
          padding={isBar ? undefined : { left: 6, right: 6 }}
        />
        <YAxis
          ticks={ticks}
          domain={[ticks[0] ?? 0, ticks.at(-1) ?? 1]}
          tickFormatter={formatTick}
          tick={TEXT}
          tickLine={false}
          axisLine={false}
          width={AXIS_WIDTH}
          interval={0}
        />
        <Tooltip
          isAnimationActive={false}
          cursor={{ stroke: "var(--mark)", strokeWidth: 1, fill: "transparent" }}
          content={({ active, payload }) => {
            const point = payload?.[0]?.payload as ChartPoint | undefined;
            return active && point ? <Readout point={point} format={format} target={target} /> : null;
          }}
        />
        {isBar && (ticks[0] ?? 0) < 0 && <ReferenceLine y={0} stroke="var(--mark)" />}
        {isBar ? (
          <Bar dataKey="value" fill="var(--mark)" maxBarSize={HAIRLINE_BAR} isAnimationActive={false} />
        ) : (
          <Line
            dataKey="value"
            stroke={joined ? "var(--ink)" : "none"}
            strokeWidth={1.5}
            dot={{ r: joined ? 3 : 2, fill: joined ? "var(--ink)" : "var(--mark)", stroke: "none" }}
            activeDot={{ r: 4, fill: "var(--ink)", stroke: "var(--bg)", strokeWidth: 2 }}
            connectNulls={false}
            isAnimationActive={false}
          />
        )}
        {target !== null && target !== undefined && (
          <ReferenceLine y={target} stroke="var(--label)" strokeDasharray="6 4" />
        )}
        <Line
          dataKey="average"
          stroke="var(--ink)"
          strokeWidth={1.5}
          dot={false}
          activeDot={{ r: 3, fill: "var(--ink)", stroke: "var(--bg)", strokeWidth: 2 }}
          connectNulls={false}
          isAnimationActive={false}
        />
      </ComposedChart>
    </div>
  );
}

interface DateTickProps {
  y?: number;
  index?: number;
  visibleTicksCount?: number;
  payload?: { value: string; coordinate: number };
}

/** The first and last dates turn inward, so neither is cut off at the edge of the plot. */
function DateTick({ y = 0, index = 0, visibleTicksCount = 0, payload }: DateTickProps) {
  const anchor = index === 0 ? "start" : index === visibleTicksCount - 1 ? "end" : "middle";
  if (!payload) return null;
  return (
    // Recharts nudges the outer ticks itself; its own coordinate is the one that matches the mark.
    <text x={payload.coordinate} y={y + 14} textAnchor={anchor} {...TEXT}>
      {formatShortDay(payload.value)}
    </text>
  );
}

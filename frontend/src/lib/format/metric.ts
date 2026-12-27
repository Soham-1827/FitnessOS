import type { Direction, MetricName, Tone } from "@/lib/api/schema";
import { formatNumber, formatSigned } from "./number";

export const NO_DATA = "No data";

type Mark = "bar" | "dot";

interface MetricFormat {
  label: string;
  /** Printed after the value. Empty when the value carries its own unit. */
  unit: string;
  digits: number;
  /** Totals are bars from zero, readings are dots. */
  mark: Mark;
}

export const METRICS: Record<MetricName, MetricFormat> = {
  sleep_hours: { label: "Sleep", unit: "h", digits: 1, mark: "bar" },
  hrv: { label: "Heart rate variability", unit: "ms", digits: 0, mark: "dot" },
  resting_heart_rate: { label: "Resting heart rate", unit: "bpm", digits: 0, mark: "dot" },
  steps: { label: "Steps", unit: "", digits: 0, mark: "bar" },
  active_calories: { label: "Active energy", unit: "kcal", digits: 0, mark: "bar" },
  weight_kg: { label: "Weight", unit: "kg", digits: 1, mark: "dot" },
  calories_in: { label: "Calories eaten", unit: "kcal", digits: 0, mark: "bar" },
  protein_g: { label: "Protein", unit: "g", digits: 0, mark: "bar" },
  energy_balance: { label: "Energy balance", unit: "kcal", digits: 0, mark: "bar" },
  water_ml: { label: "Water", unit: "ml", digits: 0, mark: "bar" },
  training_volume: { label: "Training volume", unit: "kg", digits: 0, mark: "bar" },
};

const SIGNED: ReadonlySet<MetricName> = new Set<MetricName>(["energy_balance"]);

/** The number without its unit. */
export function formatMetric(metric: MetricName, value: number): string {
  const { digits } = METRICS[metric];
  return SIGNED.has(metric) ? formatSigned(value, digits) : formatNumber(value, digits);
}

export function formatMetricWithUnit(metric: MetricName, value: number): string {
  const { unit } = METRICS[metric];
  return unit ? `${formatMetric(metric, value)} ${unit}` : formatMetric(metric, value);
}

/** Size of a change. The arrow beside it carries the sign. */
export function formatDelta(metric: MetricName, delta: number): string {
  const size = Math.abs(delta);
  const digits = metric === "hrv" || metric === "resting_heart_rate" ? 1 : METRICS[metric].digits;
  const { unit } = METRICS[metric];
  return unit ? `${formatNumber(size, digits)} ${unit}` : formatNumber(size, digits);
}

export const TONE_WORD: Record<Tone, string> = {
  good: "On track",
  caution: "Caution",
  alert: "Off track",
  neutral: "",
};

export const TONE_TEXT: Record<Tone, string> = {
  good: "text-good",
  caution: "text-caution",
  alert: "text-alert",
  neutral: "text-label",
};

export const DIRECTION_WORD: Record<Direction, string> = { up: "Up", down: "Down", flat: "Steady" };

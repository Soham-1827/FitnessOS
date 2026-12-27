import type { Progress, TodayOut, WaterOut } from "./schema";

/**
 * A stand-in until the API answers, so a tap shows at once. The refetch that follows replaces every number here.
 */
function moveBy(progress: Progress, amount: number): Progress {
  const value = progress.value + amount;
  return {
    ...progress,
    value,
    remaining: Math.max(0, progress.target - value),
    pct: progress.target > 0 ? (value / progress.target) * 100 : progress.pct,
  };
}

export function withWater(today: TodayOut, log: WaterOut): TodayOut {
  const { progress, logs } = today.water;
  return { ...today, water: { progress: moveBy(progress, log.amount_ml), logs: [...logs, log] } };
}

export function withoutWater(today: TodayOut, logId: number): TodayOut {
  const { progress, logs } = today.water;
  const log = logs.find(({ id }) => id === logId);
  if (!log) return today;
  return {
    ...today,
    water: { progress: moveBy(progress, -log.amount_ml), logs: logs.filter(({ id }) => id !== logId) },
  };
}

import { describe, expect, it } from "vitest";
import type { TodayOut, WaterOut } from "./schema";
import { withoutWater, withWater } from "./water";

const log = (id: number, amount_ml: number): WaterOut => ({
  id,
  amount_ml,
  logged_at: "2026-12-27T10:00:00Z",
  source: "manual",
});

const today = {
  water: { progress: { value: 750, target: 3000, base_target: 3000, remaining: 2250, pct: 25 }, logs: [log(1, 750)] },
} as TodayOut;

describe("optimistic water", () => {
  it("adds a pending drink without touching the original", () => {
    const next = withWater(today, log(-1, 500));
    expect(next.water.progress).toMatchObject({ value: 1250, remaining: 1750 });
    expect(next.water.logs).toHaveLength(2);
    expect(today.water.progress.value).toBe(750);
  });

  it("rolls back exactly the drink that failed, keeping later ones", () => {
    const two = withWater(withWater(today, log(-1, 500)), log(-2, 250));
    const rolledBack = withoutWater(two, -1);
    expect(rolledBack.water.progress.value).toBe(1000);
    expect(rolledBack.water.logs.map(({ id }) => id)).toEqual([1, -2]);
  });

  it("does nothing when the drink is already gone", () => {
    expect(withoutWater(today, 99)).toBe(today);
  });

  it("never shows less than nothing to go", () => {
    expect(withWater(today, log(-1, 5000)).water.progress.remaining).toBe(0);
  });
});

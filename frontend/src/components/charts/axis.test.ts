import { describe, expect, it } from "vitest";
import { axisTicks, niceTicks } from "./axis";

describe("niceTicks", () => {
  it("lands on round numbers around the data", () => {
    expect(niceTicks(44, 62)).toEqual([40, 50, 60, 70]);
    expect(niceTicks(77.8, 79.2)).toEqual([77.5, 78, 78.5, 79, 79.5]);
    expect(niceTicks(0, 15898)).toEqual([0, 10000, 20000]);
  });

  it("gives a flat series some height", () => {
    const ticks = niceTicks(80, 80);
    expect(ticks.length).toBeGreaterThan(1);
    expect(ticks[0]).toBeLessThanOrEqual(80);
    expect(ticks.at(-1)).toBeGreaterThan(80);
  });

  it("covers negative values", () => {
    expect(niceTicks(-615, 240)).toEqual([-1000, -500, 0, 500]);
  });
});

describe("axisTicks", () => {
  it("skips gaps instead of reading them as zero", () => {
    expect(axisTicks({ values: [55, null, 57], fromZero: false })[0]).toBeGreaterThan(50);
  });

  it("starts bars at zero, and survives having no data", () => {
    expect(axisTicks({ values: [7.2, 8.1], fromZero: true })[0]).toBe(0);
    expect(axisTicks({ values: [null], fromZero: true })).toEqual([0, 1]);
  });
});

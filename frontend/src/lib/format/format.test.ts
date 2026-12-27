import { describe, expect, it } from "vitest";
import { dayOf, formatCountdown, formatDay, formatTime, relativeDay, shiftDay } from "./date";
import { formatDelta, formatMetric, formatMetricWithUnit } from "./metric";
import { formatMinutes, formatNumber, formatSigned, plural } from "./number";
import { exerciseName, formatSet } from "./workout";

describe("numbers", () => {
  it("groups thousands and drops trailing zeros", () => {
    expect(formatNumber(12400)).toBe("12,400");
    expect(formatNumber(80, 2)).toBe("80");
    expect(formatNumber(82.5, 2)).toBe("82.5");
  });

  it("uses a real minus sign and never prints negative zero", () => {
    expect(formatNumber(-250)).toBe("\u2212250");
    expect(formatNumber(-0.2)).toBe("0");
    expect(formatSigned(2.5, 1)).toBe("+2.5");
    expect(formatSigned(0.01, 1)).toBe("0");
  });

  it("writes durations and counts", () => {
    expect(formatMinutes(53)).toBe("53 min");
    expect(formatMinutes(90)).toBe("1h 30m");
    expect(formatMinutes(120)).toBe("2h");
    expect(plural(1, "entry", "entries")).toBe("1 entry");
    expect(plural(3, "entry", "entries")).toBe("3 entries");
  });
});

describe("dates", () => {
  it("keeps a calendar day on that day whatever the machine's timezone", () => {
    expect(formatDay("2026-12-27")).toBe("Sun 27 Dec");
    expect(shiftDay("2026-12-31", 1)).toBe("2027-01-01");
  });

  it("shows instants in the timezone it is given", () => {
    const instant = "2026-12-27T20:15:00Z";
    expect(formatTime(instant, "UTC")).toBe("20:15");
    expect(formatTime(instant, "Asia/Kolkata")).toBe("01:45");
    expect(dayOf(instant, "Asia/Kolkata")).toBe("2026-12-28");
  });

  it("names nearby days", () => {
    expect(relativeDay("2026-12-27", "2026-12-27")).toBe("Today");
    expect(relativeDay("2026-12-28", "2026-12-27")).toBe("Tomorrow");
    expect(relativeDay("2026-12-20", "2026-12-27")).toBe("Sun 20 Dec");
  });

  it("counts down to events", () => {
    expect(formatCountdown(-2)).toBe("Under way");
    expect(formatCountdown(0.5)).toBe("in 30 min");
    expect(formatCountdown(20.33)).toBe("in 20 h");
    expect(formatCountdown(285)).toBe("in 12 days");
  });
});

describe("metrics", () => {
  it("matches the units the API uses in its own sentences", () => {
    expect(formatMetricWithUnit("sleep_hours", 7.17)).toBe("7.2 h");
    expect(formatMetric("energy_balance", -248)).toBe("\u2212248");
    expect(formatMetric("energy_balance", 120)).toBe("+120");
  });

  it("leaves the sign of a change to the arrow", () => {
    expect(formatDelta("weight_kg", -0.36)).toBe("0.4 kg");
    expect(formatDelta("steps", 1727)).toBe("1,727");
  });
});

describe("sets", () => {
  it("prints weight and reps, or reps alone for bodyweight", () => {
    expect(formatSet({ reps: 10, weight_kg: 82.5 })).toBe("82.5 × 10");
    expect(formatSet({ reps: 8, weight_kg: 0 })).toBe("8 reps");
    expect(exerciseName("bench press")).toBe("Bench press");
  });
});

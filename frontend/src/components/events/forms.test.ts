import { describe, expect, it } from "vitest";
import type { EventOut, SettingsOut } from "@/lib/api/schema";
import { toEvent, toForm } from "./eventForm";
import { toGoalsForm, toSettings } from "./goals";

const flight: EventOut = {
  id: 1,
  title: "Flight",
  kind: "flight",
  starts_at: "2026-12-28T07:15:00Z",
  ends_at: null,
  intensity: "medium",
  notes: null,
  source: "manual",
  hours_until: 20,
};

describe("event form", () => {
  it("round-trips an event through the app's timezone", () => {
    const form = toForm(flight, "Asia/Kolkata");
    expect(form.starts).toBe("2026-12-28T12:45");
    const result = toEvent(form, "Asia/Kolkata");
    expect(result.ok && result.body).toMatchObject({ starts_at: "2026-12-28T07:15:00.000Z", ends_at: null, notes: null });
  });

  it("refuses a missing name, a missing start and an end before the start", () => {
    expect(toEvent({ ...toForm(undefined, "UTC") }, "UTC")).toMatchObject({
      ok: false,
      errors: { title: expect.any(String), starts: expect.any(String) },
    });
    const backwards = { ...toForm(flight, "UTC"), ends: "2026-12-28T06:00" };
    expect(toEvent(backwards, "UTC")).toMatchObject({ ok: false, errors: { ends: expect.any(String) } });
  });
});

const settings: SettingsOut = {
  timezone: "UTC",
  calorie_target: 2400,
  protein_target_g: 150,
  carbs_target_g: 260,
  fat_target_g: 75,
  water_target_ml: 3000,
  steps_target: 9000,
  sleep_target_hours: 8,
  weekly_sessions_target: 4,
  resting_calories: 1750,
  target_weight_kg: null,
};

describe("goals form", () => {
  it("round-trips settings unchanged, blank target weight included", () => {
    expect(toSettings(toGoalsForm(settings))).toEqual({ ok: true, body: settings });
  });

  it("explains what is out of range, not whole or missing", () => {
    const result = toSettings({
      ...toGoalsForm(settings),
      calorie_target: "200",
      steps_target: "9000.5",
      water_target_ml: "",
      sleep_target_hours: "7.5",
    });
    expect(result.ok ? {} : result.errors).toEqual({
      calorie_target: "Between 800 and 10,000.",
      steps_target: "Whole numbers only.",
      water_target_ml: "Enter a number.",
    });
  });
});

import type { SettingsIn, SettingsOut } from "@/lib/api/schema";

type NumericKey = Exclude<keyof SettingsIn, "timezone">;

interface Goal {
  key: NumericKey;
  label: string;
  unit: string;
  min: number;
  max: number;
  decimals?: boolean;
  optional?: boolean;
  hint?: string;
}

/** The limits match SettingsIn in the API, which has the last word. */
export const GOAL_GROUPS: readonly { title: string; goals: readonly Goal[] }[] = [
  {
    title: "Food and water, per day",
    goals: [
      { key: "calorie_target", label: "Calories", unit: "kcal", min: 800, max: 10_000 },
      { key: "protein_target_g", label: "Protein", unit: "g", min: 0, max: 500 },
      { key: "carbs_target_g", label: "Carbs", unit: "g", min: 0, max: 1500 },
      { key: "fat_target_g", label: "Fat", unit: "g", min: 0, max: 500 },
      { key: "water_target_ml", label: "Water", unit: "ml", min: 500, max: 10_000 },
    ],
  },
  {
    title: "Movement and recovery",
    goals: [
      { key: "steps_target", label: "Steps, per day", unit: "", min: 500, max: 100_000 },
      { key: "sleep_target_hours", label: "Sleep, per night", unit: "h", min: 4, max: 12, decimals: true },
      { key: "weekly_sessions_target", label: "Sessions, per week", unit: "", min: 0, max: 14 },
    ],
  },
  {
    title: "Body",
    goals: [
      {
        key: "resting_calories",
        label: "Resting energy",
        unit: "kcal",
        min: 800,
        max: 5000,
        hint: "Burned at rest in a day. Used for energy balance.",
      },
      {
        key: "target_weight_kg",
        label: "Target weight (optional)",
        unit: "kg",
        min: 25,
        max: 400,
        decimals: true,
        optional: true,
      },
    ],
  },
];

export type GoalsForm = Record<keyof SettingsIn, string>;
export type GoalErrors = Partial<Record<NumericKey, string>>;

export function toGoalsForm(settings: SettingsOut): GoalsForm {
  const entries = Object.entries(settings).map(([key, value]) => [key, value === null ? "" : String(value)]);
  return Object.fromEntries(entries) as GoalsForm;
}

function check({ min, max, decimals, optional }: Goal, text: string): { value: number | null; error?: string } {
  if (!text.trim()) return optional ? { value: null } : { value: null, error: "Enter a number." };
  const value = Number(text.trim().replace(",", "."));
  if (!Number.isFinite(value) || value < min || value > max) {
    return { value: null, error: `Between ${min.toLocaleString("en-GB")} and ${max.toLocaleString("en-GB")}.` };
  }
  return !decimals && !Number.isInteger(value) ? { value: null, error: "Whole numbers only." } : { value };
}

export function toSettings(form: GoalsForm): { ok: true; body: SettingsIn } | { ok: false; errors: GoalErrors } {
  const checked = GOAL_GROUPS.flatMap(({ goals }) => goals).map((goal) => ({ key: goal.key, ...check(goal, form[goal.key]) }));
  const failed = checked.filter(({ error }) => error);
  if (failed.length > 0) return { ok: false, errors: Object.fromEntries(failed.map(({ key, error }) => [key, error])) };
  const values = Object.fromEntries(checked.map(({ key, value }) => [key, value]));
  return { ok: true, body: { ...values, timezone: form.timezone } as SettingsIn };
}

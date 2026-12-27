import type {
  Action,
  Band,
  EventKind,
  Focus,
  Intensity,
  Level,
  OverloadStatus,
  Tone,
  WorkoutKind,
} from "@/lib/api/schema";

export const ACTION: Record<Action, { label: string; tone: Tone }> = {
  keep: { label: "On plan", tone: "good" },
  reduce: { label: "Plan reduced", tone: "caution" },
  swap: { label: "Plan changed", tone: "caution" },
  rest: { label: "Rest today", tone: "alert" },
};

export const BAND: Record<Band, { label: string; tone: Tone }> = {
  ready: { label: "Ready", tone: "good" },
  moderate: { label: "Moderate", tone: "caution" },
  recover: { label: "Recover", tone: "alert" },
};

export const FOCUS: Record<Focus, string> = {
  push: "Push",
  pull: "Pull",
  legs: "Legs",
  upper: "Upper body",
  full_body: "Full body",
  cardio: "Cardio",
  mobility: "Mobility",
  rest: "Rest",
};

export const INTENSITY: Record<Intensity, string> = {
  heavy: "Heavy",
  moderate: "Moderate",
  easy: "Easy",
  rest: "Rest",
};

export const EVENT_KIND: Record<EventKind, string> = {
  race: "Race",
  trip: "Trip",
  flight: "Flight",
  late_dinner: "Late dinner",
  busy_day: "Busy day",
  exam: "Exam",
  other: "Other",
};

export const LEVEL: Record<Level, string> = { low: "Low", medium: "Medium", high: "High" };

export const WORKOUT_KIND: Record<WorkoutKind, string> = {
  strength: "Strength",
  run: "Run",
  walk: "Walk",
  cycle: "Cycle",
  swim: "Swim",
  mobility: "Mobility",
  other: "Other",
};

export const OVERLOAD: Record<OverloadStatus, { label: string; tone: Tone }> = {
  first: { label: "First session", tone: "neutral" },
  progressed: { label: "Progressed", tone: "good" },
  held: { label: "Held", tone: "neutral" },
  regressed: { label: "Regressed", tone: "caution" },
};

export function options<K extends string>(labels: Record<K, string>): { value: K; label: string }[] {
  return (Object.keys(labels) as K[]).map((value) => ({ value, label: labels[value] }));
}

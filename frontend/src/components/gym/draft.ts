import type { ExerciseSummary, SessionPlan, SetIn, WorkoutIn, WorkoutKind } from "@/lib/api/schema";
import { toInstant } from "@/lib/time/zoned";

/** What the workout form holds. Numbers stay text until they are saved, so half-typed input survives. */
export interface SetDraft {
  id: string;
  reps: string;
  weight: string;
  rpe: string;
  isWarmup: boolean;
}

export interface ExerciseDraft {
  id: string;
  name: string;
  sets: SetDraft[];
}

export interface WorkoutDraft {
  name: string;
  kind: WorkoutKind;
  /** Wall-clock text in the app's timezone. Empty means now. */
  startedAt: string;
  duration: string;
  distance: string;
  calories: string;
  notes: string;
  exercises: ExerciseDraft[];
}

export type Errors = Record<string, string>;

export type Converted = { ok: true; body: WorkoutIn } | { ok: false; errors: Errors };

const newId = () => crypto.randomUUID();

export const newSet = (from?: Partial<SetDraft>): SetDraft => ({
  reps: "",
  weight: "",
  rpe: "",
  isWarmup: false,
  ...from,
  id: newId(),
});

export const newExercise = (): ExerciseDraft => ({ id: newId(), name: "", sets: [newSet()] });

function kindOf(focus: SessionPlan["focus"] | undefined): WorkoutKind {
  if (focus === "cardio") return "run";
  return focus === "mobility" ? "mobility" : "strength";
}

/** Starts from the session recommended for today, when there is one. */
export const newDraft = (session?: Pick<SessionPlan, "name" | "focus"> | null): WorkoutDraft => ({
  name: session?.name ?? "",
  kind: kindOf(session?.focus),
  startedAt: "",
  duration: "",
  distance: "",
  calories: "",
  notes: "",
  exercises: [newExercise()],
});

export const hasDistance = (kind: WorkoutKind) => ["run", "walk", "cycle", "swim"].includes(kind);

/** Same weight and reps again. Effort is a fresh judgement each time, so RPE is not copied. */
export function repeatLastSet(exercise: ExerciseDraft): ExerciseDraft {
  const last = exercise.sets.at(-1);
  return { ...exercise, sets: [...exercise.sets, newSet(last && { ...last, rpe: "" })] };
}

const isBlankSet = ({ reps, weight, rpe }: SetDraft) => !reps.trim() && !weight.trim() && !rpe.trim();
const isBlankExercise = ({ name, sets }: ExerciseDraft) => !name.trim() && sets.every(isBlankSet);

export const isUntouched = (draft: WorkoutDraft) =>
  draft.exercises.every(isBlankExercise) && !draft.duration && !draft.distance && !draft.calories && !draft.notes;

export function findExercise(exercises: readonly ExerciseSummary[], name: string): ExerciseSummary | undefined {
  const wanted = name.trim().toLowerCase();
  return wanted ? exercises.find((exercise) => exercise.name.toLowerCase() === wanted) : undefined;
}

interface Range {
  min: number;
  max: number;
  whole?: boolean;
}

function readNumber(text: string, { min, max, whole = false }: Range): number | null {
  const value = Number(text.trim().replace(",", "."));
  const isValid = Number.isFinite(value) && value >= min && value <= max && (!whole || Number.isInteger(value));
  return isValid ? value : null;
}

/** Records an error and returns null when the text is not a number in range. Blank is simply absent. */
function optional(text: string, range: Range, key: string, message: string, errors: Errors): number | null {
  if (!text.trim()) return null;
  const value = readNumber(text, range);
  if (value === null) errors[key] = message;
  return value;
}

function convertSet(set: SetDraft, exercise: string, errors: Errors): SetIn {
  const reps = readNumber(set.reps, { min: 1, max: 1000, whole: true });
  if (reps === null) errors[`${set.id}.reps`] = "Reps: 1 to 1,000";
  const weight = optional(set.weight, { min: 0, max: 1000 }, `${set.id}.weight`, "Weight: 0 to 1,000 kg", errors);
  const rpe = optional(set.rpe, { min: 1, max: 10 }, `${set.id}.rpe`, "RPE: 1 to 10", errors);
  return { exercise, reps: reps ?? 0, weight_kg: weight ?? 0, rpe, is_warmup: set.isWarmup };
}

export function toWorkout(draft: WorkoutDraft, timezone: string): Converted {
  const errors: Errors = {};
  const name = draft.name.trim();
  if (!name) errors.name = "Give the workout a name.";

  const sets = draft.exercises
    .filter((exercise) => !isBlankExercise(exercise))
    .flatMap((exercise) => {
      const exerciseName = exercise.name.trim();
      if (!exerciseName) errors[`${exercise.id}.name`] = "Name this exercise.";
      const filled = exercise.sets.filter((set) => !isBlankSet(set));
      if (filled.length === 0) errors[`${exercise.id}.sets`] = "Add at least one set, or remove this exercise.";
      return filled.map((set) => convertSet(set, exerciseName, errors));
    });

  const { duration, distance, calories } = draft;
  const body: WorkoutIn = {
    name,
    kind: draft.kind,
    started_at: draft.startedAt ? toInstant(draft.startedAt, timezone) : null,
    duration_min: optional(duration, { min: 0, max: 1440 }, "duration", "0 to 1,440 minutes", errors),
    distance_km: hasDistance(draft.kind)
      ? optional(distance, { min: 0, max: 1000 }, "distance", "0 to 1,000 km", errors)
      : null,
    calories: optional(calories, { min: 0, max: 20_000 }, "calories", "0 to 20,000 kcal", errors),
    notes: draft.notes.trim() || null,
    sets,
  };
  return Object.keys(errors).length > 0 ? { ok: false, errors } : { ok: true, body };
}

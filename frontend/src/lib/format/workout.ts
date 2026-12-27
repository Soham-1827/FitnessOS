import type { SetOut, WorkoutOut } from "@/lib/api/schema";
import { formatMinutes, formatNumber } from "./number";

/** The numbers worth a line: only the ones that were recorded. */
export function workoutFacts(workout: WorkoutOut): string[] {
  const { duration_min: duration, distance_km: distance, calories, volume_kg: volume } = workout;
  return [
    duration ? formatMinutes(duration) : null,
    distance ? `${formatNumber(distance, 2)} km` : null,
    volume > 0 ? `${formatNumber(volume)} kg` : null,
    calories ? `${formatNumber(calories)} kcal` : null,
  ].filter((fact) => fact !== null);
}

/** The API stores exercise names in lower case, so that "Squat" and "squat" are one lift. */
export const exerciseName = (name: string) => name.charAt(0).toUpperCase() + name.slice(1);

/** "80 × 10". Bodyweight sets have no weight to print. */
export function formatSet({ reps, weight_kg: weight }: Pick<SetOut, "reps" | "weight_kg">): string {
  return weight > 0 ? `${formatNumber(weight, 2)} × ${reps}` : `${reps} reps`;
}

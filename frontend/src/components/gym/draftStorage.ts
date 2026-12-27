import type { WorkoutDraft } from "./draft";

/** Survives a closed dialog, a reload and a phone that locks between sets. Stays in this browser. */
const KEY = "fitness-os.workout-draft.v1";

export function loadDraft(): WorkoutDraft | null {
  try {
    const stored = localStorage.getItem(KEY);
    const draft = stored ? (JSON.parse(stored) as WorkoutDraft) : null;
    return draft && typeof draft.name === "string" && Array.isArray(draft.exercises) ? draft : null;
  } catch {
    return null;
  }
}

export function storeDraft(draft: WorkoutDraft | null): void {
  try {
    if (draft) localStorage.setItem(KEY, JSON.stringify(draft));
    else localStorage.removeItem(KEY);
  } catch {
    // Storage can be full or blocked. The form still works; only the safety net is gone.
  }
}

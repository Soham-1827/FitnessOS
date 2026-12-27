import type { EventIn, EventKind, EventOut, Level } from "@/lib/api/schema";
import { toInstant, toLocalInput } from "@/lib/time/zoned";

export interface EventForm {
  title: string;
  kind: EventKind;
  /** Wall-clock text in the app's timezone. */
  starts: string;
  ends: string;
  intensity: Level;
  notes: string;
}

export type EventErrors = Partial<Record<"title" | "starts" | "ends", string>>;

export function toForm(event: EventOut | undefined, timezone: string): EventForm {
  if (!event) return { title: "", kind: "race", starts: "", ends: "", intensity: "medium", notes: "" };
  return {
    title: event.title,
    kind: event.kind,
    starts: toLocalInput(event.starts_at, timezone),
    ends: event.ends_at ? toLocalInput(event.ends_at, timezone) : "",
    intensity: event.intensity,
    notes: event.notes ?? "",
  };
}

export function toEvent(
  form: EventForm,
  timezone: string,
): { ok: true; body: EventIn } | { ok: false; errors: EventErrors } {
  const errors: EventErrors = {
    ...(!form.title.trim() && { title: "Give the event a name." }),
    ...(!form.starts && { starts: "Choose when it starts." }),
    // Same format on both sides, so text order is time order.
    ...(form.ends && form.starts && form.ends < form.starts && { ends: "This is before the start." }),
  };
  if (Object.keys(errors).length > 0) return { ok: false, errors };
  return {
    ok: true,
    body: {
      title: form.title.trim(),
      kind: form.kind,
      starts_at: toInstant(form.starts, timezone),
      ends_at: form.ends ? toInstant(form.ends, timezone) : null,
      intensity: form.intensity,
      notes: form.notes.trim() || null,
    },
  };
}

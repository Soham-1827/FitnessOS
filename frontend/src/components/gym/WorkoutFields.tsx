import { SelectField, TextAreaField, TextField } from "@/components/ui/Field";
import type { WorkoutKind } from "@/lib/api/schema";
import { options, WORKOUT_KIND } from "@/lib/format/labels";
import { type Errors, hasDistance, type WorkoutDraft } from "./draft";

const KINDS = options(WORKOUT_KIND);

interface WorkoutFieldsProps {
  draft: WorkoutDraft;
  errors: Errors;
  onChange: (draft: WorkoutDraft) => void;
}

export function WorkoutFields({ draft, errors, onChange }: WorkoutFieldsProps) {
  const text = (key: "name" | "duration" | "distance" | "calories" | "startedAt" | "notes") => ({
    value: draft[key],
    error: errors[key],
    onChange: (event: { target: { value: string } }) => onChange({ ...draft, [key]: event.target.value }),
  });

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
      <TextField
        label="Workout name"
        className="col-span-2"
        maxLength={120}
        autoComplete="off"
        data-autofocus={draft.name ? undefined : true}
        {...text("name")}
      />
      <SelectField
        label="Type"
        options={KINDS}
        value={draft.kind}
        onChange={(event) => onChange({ ...draft, kind: event.target.value as WorkoutKind })}
      />
      <TextField
        label="Duration"
        unit="min" type="number"
        inputMode="numeric"
        min={0}
        step="any"
        data-autofocus={(draft.name && draft.kind !== "strength") || undefined}
        {...text("duration")}
      />
      {hasDistance(draft.kind) && (
        <TextField label="Distance" unit="km" type="number" inputMode="decimal" min={0} step="any" {...text("distance")} />
      )}
      <details className="group col-span-full" open={Boolean(errors.calories) || undefined}>
        <summary className="tap inline-flex list-none items-center text-small text-label hover:text-ink">
          Start time, calories and notes
        </summary>
        <div className="mt-2 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <TextField label="Started" type="datetime-local" hint="Leave empty for now." {...text("startedAt")} />
          <TextField label="Active calories" unit="kcal" type="number" inputMode="numeric" min={0} {...text("calories")} />
          <TextAreaField label="Notes" className="sm:col-span-2" maxLength={2000} {...text("notes")} />
        </div>
      </details>
    </div>
  );
}

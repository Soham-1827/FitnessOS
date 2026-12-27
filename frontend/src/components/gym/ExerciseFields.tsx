"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/Button";
import { TextField } from "@/components/ui/Field";
import type { ExerciseSummary } from "@/lib/api/schema";
import { formatShortDay } from "@/lib/format/date";
import { exerciseName, formatSet } from "@/lib/format/workout";
import { type Errors, type ExerciseDraft, findExercise, newSet, repeatLastSet, type SetDraft } from "./draft";
import { SET_COLUMNS, SetFields } from "./SetFields";

interface ExerciseFieldsProps {
  number: number;
  /** Puts the cursor here when the dialog opens. */
  startsHere: boolean;
  exercise: ExerciseDraft;
  known: readonly ExerciseSummary[];
  errors: Errors;
  onChange: (exercise: ExerciseDraft) => void;
  onRemove: () => void;
}

export function ExerciseFields({ number, startsHere, exercise, known, errors, onChange, onRemove }: ExerciseFieldsProps) {
  const listId = useId();
  const [focusSetId, setFocusSetId] = useState<string | null>(null);
  const history = findExercise(known, exercise.name);

  const addSet = () => {
    const next = repeatLastSet(exercise);
    onChange(next);
    setFocusSetId(next.sets.at(-1)?.id ?? null);
  };

  const changeSet = (set: SetDraft) =>
    onChange({ ...exercise, sets: exercise.sets.map((item) => (item.id === set.id ? set : item)) });

  const goToNextSet = (index: number) => {
    const next = exercise.sets[index + 1];
    if (next) setFocusSetId(next.id);
    else addSet();
  };

  const setsError = errors[`${exercise.id}.sets`];

  return (
    <fieldset className="min-w-0 border-t border-line pt-4">
      <legend className="sr-only">Exercise {number}</legend>
      <div className="flex items-end gap-3">
        <TextField
          label="Exercise"
          className="flex-1"
          list={listId}
          data-autofocus={startsHere || undefined}
          maxLength={80}
          autoComplete="off"
          value={exercise.name}
          error={errors[`${exercise.id}.name`]}
          onChange={(event) => onChange({ ...exercise, name: event.target.value })}
        />
        <Button variant="quiet" className="px-2" aria-label={`Remove exercise ${number}`} onClick={onRemove}>
          Remove
        </Button>
      </div>
      <datalist id={listId}>
        {known.map(({ id, name }) => (
          <option key={id} value={exerciseName(name)} />
        ))}
      </datalist>

      {history?.next_target && (
        <NextTargetHint
          history={history}
          onUse={({ weight_kg: weight, reps }) => {
            const filled = { weight: weight > 0 ? String(weight) : "", reps: String(reps) };
            const [first = newSet(), ...rest] = exercise.sets;
            onChange({ ...exercise, sets: [{ ...first, ...filled }, ...rest] });
          }}
        />
      )}

      <div aria-hidden className={`${SET_COLUMNS} mt-4 text-micro text-label`}>
        <span>Set</span>
        <span>Reps</span>
        <span>kg</span>
        <span>RPE</span>
        <span className="text-center">Warm-up</span>
        <span />
      </div>
      <div className="mt-1 space-y-2">
        {exercise.sets.map((set, index) => (
          <SetFields
            key={set.id}
            number={index + 1}
            set={set}
            errors={errors}
            isFocused={focusSetId === set.id}
            onChange={changeSet}
            onEnter={() => goToNextSet(index)}
            onRemove={
              exercise.sets.length > 1
                ? () => onChange({ ...exercise, sets: exercise.sets.filter(({ id }) => id !== set.id) })
                : undefined
            }
          />
        ))}
      </div>
      {setsError && <p className="mt-2 text-micro text-alert">{setsError}</p>}
      <div className="mt-3 flex items-center gap-4">
        <Button onClick={addSet}>Repeat last set</Button>
        <span className="hidden text-micro text-label sm:inline">Enter does the same. No weight means bodyweight.</span>
      </div>
    </fieldset>
  );
}

interface NextTargetHintProps {
  history: ExerciseSummary;
  onUse: (target: NonNullable<ExerciseSummary["next_target"]>) => void;
}

function NextTargetHint({ history, onUse }: NextTargetHintProps) {
  const { next_target: target, last_date: lastDate } = history;
  if (!target) return null;
  return (
    <p className="mt-2 flex flex-wrap items-center gap-x-3 text-small text-label">
      <span>
        Aim for <span className="num text-ink">{formatSet(target)}</span>
        {lastDate && (
          <>
            , last done <span className="num">{formatShortDay(lastDate)}</span>
          </>
        )}
      </span>
      <Button variant="link" onClick={() => onUse(target)}>
        Use target
      </Button>
    </p>
  );
}

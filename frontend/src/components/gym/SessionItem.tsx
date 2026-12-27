"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/LazyConfirmDialog";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import type { WorkoutOut } from "@/lib/api/schema";
import { formatDay, relativeDay } from "@/lib/format/date";
import { workoutFacts } from "@/lib/format/workout";
import { ExerciseRow } from "./ExerciseRow";

export function SessionItem({ workout, today }: { workout: WorkoutOut; today?: string }) {
  const { id, name, date, kind, notes, exercises } = workout;
  const [isEditing, setIsEditing] = useState(false);
  const [isConfirming, setIsConfirming] = useState(false);
  const toast = useToast();
  const day = today ? relativeDay(date, today) : formatDay(date);

  const removeSet = useMutation({
    mutationFn: (setId: number) => request("delete", "/api/sets/{set_id}", { params: { set_id: setId } }),
    onError: (error) => toast({ failed: true, message: `Could not remove the set. ${errorMessage(error)}` }),
  });
  const removeWorkout = useMutation({
    mutationFn: () => request("delete", "/api/workouts/{workout_id}", { params: { workout_id: id } }),
    onSuccess: () => toast({ message: `Deleted ${name}, ${day.toLowerCase()}.` }),
  });

  return (
    <article aria-label={`${name}, ${day}`}>
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h3 className="text-body font-medium">{name}</h3>
        <p className="num text-small text-label">{[day, ...workoutFacts(workout)].join(", ")}</p>
        <div className="ml-auto flex gap-4">
          {exercises.length > 0 && (
            <Button variant="quiet" aria-pressed={isEditing} onClick={() => setIsEditing((editing) => !editing)}>
              {isEditing ? "Done" : "Edit sets"}
            </Button>
          )}
          <Button variant="quiet" onClick={() => setIsConfirming(true)}>
            Delete
          </Button>
        </div>
      </header>
      {exercises.length > 0 ? (
        <ul className="mt-2">
          {exercises.map((exercise) => (
            <ExerciseRow
              key={exercise.exercise_id}
              exercise={exercise}
              onRemoveSet={isEditing ? (setId) => removeSet.mutate(setId) : undefined}
            />
          ))}
        </ul>
      ) : (
        kind === "strength" && <p className="mt-1 text-small text-label">No sets recorded.</p>
      )}
      {notes && <p className="mt-2 max-w-prose text-small text-label">{notes}</p>}
      {isConfirming && (
        <ConfirmDialog
          title="Delete workout?"
          confirmLabel="Delete workout"
          busyLabel="Deleting"
          busy={removeWorkout.isPending}
          error={removeWorkout.error}
          onConfirm={() => removeWorkout.mutate()}
          onClose={() => setIsConfirming(false)}
        >
          <p>
            {name}, {day.toLowerCase()}, with all its sets. Volume, records and progress are worked out again without it.
          </p>
        </ConfirmDialog>
      )}
    </article>
  );
}

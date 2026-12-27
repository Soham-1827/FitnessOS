"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorHints, errorMessage } from "@/lib/api/errors";
import { exercisesQuery, settingsQuery } from "@/lib/api/queries";
import type { SessionPlan, WorkoutIn } from "@/lib/api/schema";
import { type Errors, isUntouched, newDraft, newExercise, toWorkout, type WorkoutDraft } from "./draft";
import { loadDraft, storeDraft } from "./draftStorage";
import { ExerciseFields } from "./ExerciseFields";
import { WorkoutFields } from "./WorkoutFields";

interface WorkoutDialogProps {
  /** What the form starts from. */
  session?: SessionPlan | null;
  onClose: () => void;
}

function useSaveWorkout(onSaved: () => void) {
  const toast = useToast();
  const undo = useMutation({
    mutationFn: (id: number) => request("delete", "/api/workouts/{workout_id}", { params: { workout_id: id } }),
    onSuccess: () => toast({ message: "Workout removed." }),
    onError: (error) => toast({ failed: true, message: `Could not undo. ${errorMessage(error)}` }),
  });
  return useMutation({
    mutationFn: async (body: WorkoutIn) => (await request("post", "/api/workouts", { body })).data,
    onSuccess: ({ id, name }) => {
      onSaved();
      toast({ message: `Saved ${name}.`, action: { label: "Undo", run: () => undo.mutate(id) } });
    },
  });
}

export function WorkoutDialog({ session, onClose }: WorkoutDialogProps) {
  const [restored, setRestored] = useState(loadDraft);
  const [draft, setDraft] = useState<WorkoutDraft>(() => restored ?? newDraft(session));
  const [errors, setErrors] = useState<Errors>({});
  const exercises = useQuery(exercisesQuery);
  const settings = useQuery(settingsQuery);
  const save = useSaveWorkout(() => {
    storeDraft(null);
    onClose();
  });

  const change = (next: WorkoutDraft) => {
    setDraft(next);
    storeDraft(isUntouched(next) ? null : next);
  };

  const startOver = () => {
    storeDraft(null);
    setRestored(null);
    setErrors({});
    setDraft(newDraft(session));
  };

  const submit = () => {
    const converted = toWorkout(draft, settings.data?.timezone ?? "UTC");
    setErrors(converted.ok ? {} : converted.errors);
    if (converted.ok) save.mutate(converted.body);
  };

  const problems = Object.keys(errors).length;

  return (
    <Dialog title="Log workout" width="wide" onClose={onClose}>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        {restored && (
          <p className="mb-6 flex flex-wrap items-center gap-x-4 border-b border-line pb-2 text-small text-label">
            This is the workout you had not saved yet.
            <Button variant="link" onClick={startOver}>
              Start over
            </Button>
          </p>
        )}

        <WorkoutFields draft={draft} errors={errors} onChange={change} />

        <div className="mt-8 space-y-8">
          {draft.exercises.map((exercise, index) => (
            <ExerciseFields
              key={exercise.id}
              number={index + 1}
              startsHere={index === 0 && draft.name !== "" && draft.kind === "strength"}
              exercise={exercise}
              known={exercises.data ?? []}
              errors={errors}
              onChange={(next) =>
                change({ ...draft, exercises: draft.exercises.map((item) => (item.id === next.id ? next : item)) })
              }
              onRemove={() =>
                change({ ...draft, exercises: draft.exercises.filter((item) => item.id !== exercise.id) })
              }
            />
          ))}
        </div>
        <Button
          className="mt-6"
          onClick={() => change({ ...draft, exercises: [...draft.exercises, newExercise()] })}
        >
          Add exercise
        </Button>

        <footer className="sticky -bottom-4 -mx-4 mt-8 flex flex-wrap items-center justify-end gap-x-4 gap-y-2 border-t border-line bg-surface px-4 py-3 sm:-bottom-6 sm:-mx-6 sm:px-6">
          <p role="alert" className="w-full text-small text-alert sm:mr-auto sm:w-auto">
            {problems > 0 && `Not saved. ${problems === 1 ? "One field needs" : `${problems} fields need`} a look.`}
            {save.isError && `Not saved. ${[errorMessage(save.error), ...errorHints(save.error)].join(" ")}`}
          </p>
          <Button onClick={onClose}>Close</Button>
          <Button type="submit" variant="primary" busy={save.isPending && "Saving"}>
            Save workout
          </Button>
        </footer>
      </form>
    </Dialog>
  );
}

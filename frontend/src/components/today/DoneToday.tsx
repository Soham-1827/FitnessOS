"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Section } from "@/components/ui/Section";
import type { SessionPlan, WorkoutOut } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { OVERLOAD } from "@/lib/format/labels";
import { TONE_TEXT } from "@/lib/format/metric";
import { exerciseName, workoutFacts } from "@/lib/format/workout";

const WorkoutDialog = dynamic(() => import("@/components/gym/WorkoutDialog").then((module) => module.WorkoutDialog));

interface DoneTodayProps {
  workouts: WorkoutOut[];
  session: SessionPlan | null;
}

export function DoneToday({ workouts, session }: DoneTodayProps) {
  const [isLogging, setIsLogging] = useState(false);
  return (
    <Section
      title="Done today"
      aside={
        <Button variant={workouts.length === 0 ? "primary" : "secondary"} onClick={() => setIsLogging(true)}>
          Log workout
        </Button>
      }
    >
      {workouts.length === 0 && <p className="text-small text-label">No workout logged yet.</p>}
      <ul className="space-y-4">
        {workouts.map((workout) => (
          <li key={workout.id}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-6">
              <h3 className="text-body">{workout.name}</h3>
              <p className="num text-small text-label">{workoutFacts(workout).join(", ")}</p>
            </div>
            {workout.exercises.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-small text-label">
                {workout.exercises.map(({ exercise_id: id, name, overload }) => (
                  <li key={id}>
                    {exerciseName(name)}{" "}
                    <span className={cx("text-micro", TONE_TEXT[OVERLOAD[overload.status].tone])}>
                      {OVERLOAD[overload.status].label}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
      {isLogging && <WorkoutDialog session={session} onClose={() => setIsLogging(false)} />}
    </Section>
  );
}

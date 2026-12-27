"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useState } from "react";
import { PageHeader } from "@/components/shell/PageHeader";
import { Button } from "@/components/ui/Button";
import { todayQuery } from "@/lib/api/queries";
import { ExerciseProgressPanel } from "./ExerciseProgressPanel";
import { SessionList } from "./SessionList";
import { WeeklyPlan } from "./WeeklyPlan";
import { WeekSummary } from "./WeekSummary";

const WorkoutDialog = dynamic(() => import("./WorkoutDialog").then((module) => module.WorkoutDialog));

export function GymView() {
  const [isLogging, setIsLogging] = useState(false);
  const { data: today } = useQuery(todayQuery);
  return (
    <>
      <PageHeader title="Gym" />
      <div className="space-y-10 lg:space-y-12">
        <WeekSummary
          action={
            <Button variant="primary" onClick={() => setIsLogging(true)}>
              Log workout
            </Button>
          }
        />
        <ExerciseProgressPanel />
        <SessionList today={today?.date} />
        <WeeklyPlan today={today?.date} />
      </div>
      {isLogging && (
        <WorkoutDialog
          session={today?.briefing.adjustment.session}
          onClose={() => setIsLogging(false)}
        />
      )}
    </>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { planQuery } from "@/lib/api/queries";
import type { PlannedSession } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { WEEKDAYS } from "@/lib/format/date";
import { FOCUS, INTENSITY } from "@/lib/format/labels";

const PlanForm = dynamic(() => import("./PlanForm").then((module) => module.PlanForm), {
  loading: () => <RuledSkeleton className="h-96" />,
});

/** The API wants all seven days. A plan that was never set starts as rest. */
function fullWeek(plan: PlannedSession[]): PlannedSession[] {
  return WEEKDAYS.map(
    (_, weekday) =>
      plan.find((day) => day.weekday === weekday) ?? { weekday, name: "Rest", focus: "rest", intensity: "rest" },
  );
}

/** 0 is Monday, as in the API. */
const weekdayOf = (date: string) => (new Date(`${date}T00:00:00Z`).getUTCDay() + 6) % 7;

export function WeeklyPlan({ today }: { today?: string }) {
  const { data, error, refetch } = useQuery(planQuery);
  const [draft, setDraft] = useState<PlannedSession[] | null>(null);

  if (data && draft) return <PlanForm draft={draft} onChange={setDraft} onClose={() => setDraft(null)} />;

  return (
    <Section title="Weekly plan" aside={data && <Button onClick={() => setDraft(fullWeek(data))}>Edit plan</Button>}>
      {!data && error && <LoadError what="the weekly plan" error={error} onRetry={() => void refetch()} />}
      {!data && !error && (
        <>
          <LoadingNote what="the weekly plan" />
          <RuledSkeleton className="h-72" />
        </>
      )}
      {data && (
        <ol>
          {fullWeek(data).map((day) => (
            <PlanDay key={day.weekday} day={day} isToday={today !== undefined && weekdayOf(today) === day.weekday} />
          ))}
        </ol>
      )}
    </Section>
  );
}

function PlanDay({ day, isToday }: { day: PlannedSession; isToday: boolean }) {
  const isRest = day.focus === "rest";
  const detail = isRest ? "" : `${FOCUS[day.focus]}, ${INTENSITY[day.intensity].toLowerCase()}`;
  return (
    <li
      aria-current={isToday ? "date" : undefined}
      className="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-4 border-t border-line py-2.5 text-small first:border-t-0 sm:grid-cols-[11rem_13rem_minmax(0,1fr)]"
    >
      <span className={isToday ? "text-ink" : "text-label"}>
        {WEEKDAYS[day.weekday]}
        {isToday && <span className="text-micro text-label"> today</span>}
      </span>
      <span className={cx("min-w-0 break-words", isRest && "text-label")}>{day.name}</span>
      {detail && <span className="col-start-2 text-label sm:col-start-3">{detail}</span>}
    </li>
  );
}

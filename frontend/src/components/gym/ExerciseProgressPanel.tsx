"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { SeriesChart } from "@/components/charts/LazySeriesChart";
import { SelectField } from "@/components/ui/Field";
import { Empty, LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { Prose } from "@/components/ui/Prose";
import { exerciseProgressQuery, exercisesQuery } from "@/lib/api/queries";
import type { ExerciseProgress, ExerciseSummary } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { OVERLOAD } from "@/lib/format/labels";
import { NO_DATA, TONE_TEXT } from "@/lib/format/metric";
import { formatNumber } from "@/lib/format/number";
import { exerciseName, formatSet } from "@/lib/format/workout";
import { ExerciseTable } from "./ExerciseTable";

const ProgressTable = dynamic(() => import("./ProgressTable").then((module) => module.ProgressTable));

export function ExerciseProgressPanel() {
  const { data: exercises, error, refetch } = useQuery(exercisesQuery);
  const [selected, select] = useSelectedExercise(exercises);

  return (
    <Section title="Exercise progress">
      {!exercises && error && <LoadError what="exercises" error={error} onRetry={() => void refetch()} />}
      {!exercises && !error && (
        <>
          <LoadingNote what="exercises" />
          <RuledSkeleton className="h-[46rem]" />
        </>
      )}
      {exercises && !selected && (
        <Empty title="No exercises yet">
          Log a workout, or type something like &ldquo;bench press 3x10 80kg&rdquo; in quick add.
        </Empty>
      )}
      {exercises && selected && (
        <>
          <SelectField
            label="Exercise"
            className="max-w-sm"
            value={selected.id}
            options={exercises.map(({ id, name }) => ({ value: id, label: exerciseName(name) }))}
            onChange={(event) => select(Number(event.target.value))}
          />
          <SelectedExercise key={selected.id} exercise={selected} />
          <ExerciseTable exercises={exercises} selectedId={selected.id} onSelect={select} />
        </>
      )}
    </Section>
  );
}

/** Kept in the URL, so a reload or a bookmark opens the same lift. */
function useSelectedExercise(exercises: ExerciseSummary[] | undefined) {
  const router = useRouter();
  const pathname = usePathname();
  const wanted = Number(useSearchParams().get("exercise"));
  const selected = exercises?.find(({ id }) => id === wanted) ?? exercises?.[0];
  const select = (id: number) => router.replace(`${pathname}?exercise=${id}`, { scroll: false });
  return [selected, select] as const;
}

function SelectedExercise({ exercise }: { exercise: ExerciseSummary }) {
  const { data, error, refetch } = useQuery(exerciseProgressQuery(exercise.id));
  return (
    <div className="mt-6 grid gap-x-16 gap-y-8 lg:grid-cols-[20rem_minmax(0,1fr)]">
      <NextSession exercise={exercise} />
      <div className="min-w-0">
        {data && <ProgressCharts progress={data} />}
        {!data && error && <LoadError what={exerciseName(exercise.name)} error={error} onRetry={() => void refetch()} />}
        {!data && !error && <RuledSkeleton className="h-52" />}
      </div>
    </div>
  );
}

function NextSession({ exercise }: { exercise: ExerciseSummary }) {
  const { next_target: target, status, best_e1rm_kg: best, last_top_weight_kg: top } = exercise;
  const result = status ? OVERLOAD[status] : null;
  return (
    <div className="min-w-0">
      <h3 className="text-small text-label">Next time</h3>
      <p className="num mt-1 text-reading">{target ? formatSet(target) : NO_DATA}</p>
      {target && (
        <p className="mt-2 text-small text-label">
          <Prose>{target.reason}</Prose>
        </p>
      )}
      <dl className="mt-5 text-small">
        <Row label="Last session">
          {result ? <span className={TONE_TEXT[result.tone]}>{result.label}</span> : NO_DATA}
        </Row>
        <Row label="Last top weight">{weight(top)}</Row>
        <Row label="Best estimated 1-rep max">{weight(best)}</Row>
      </dl>
    </div>
  );
}

const weight = (value: number | null) =>
  value === null ? NO_DATA : value === 0 ? "Bodyweight" : <span className="num">{formatNumber(value, 1)} kg</span>;

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-t border-line py-2">
      <dt className="text-label">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function ProgressCharts({ progress }: { progress: ExerciseProgress }) {
  const { sessions } = progress;
  if (sessions.length === 0) return <Empty title="No working sets recorded">Warm-ups are left out of progress.</Empty>;

  const isBodyweight = sessions.every(({ top_weight_kg: top }) => top === 0);
  const strength = isBodyweight
    ? { label: "Total reps", key: "total_reps", unit: "reps" }
    : ({ label: "Estimated 1-rep max", key: "e1rm_kg", unit: "kg" } as const);
  const charts = isBodyweight
    ? [{ ...strength, mark: "dot" as const }]
    : [
        { ...strength, mark: "dot" as const },
        { label: "Volume", key: "volume_kg", unit: "kg", mark: "bar" as const },
      ];

  return (
    <>
      <div className={cx("grid gap-x-10 gap-y-8", charts.length > 1 && "sm:grid-cols-2")}>
        {charts.map(({ label, key, unit, mark }) => (
          <figure key={key} className="min-w-0">
            <figcaption className="mb-3 text-small text-label">
              {label}, {unit}
            </figcaption>
            <SeriesChart
              label={label}
              mark={mark}
              joined
              points={sessions.map((session) => ({
                date: session.date,
                value: session[key as "e1rm_kg" | "volume_kg" | "total_reps"],
              }))}
              format={(value) => `${formatNumber(value, 1)} ${unit}`}
            />
          </figure>
        ))}
      </div>
      <ProgressTable sessions={sessions} />
    </>
  );
}

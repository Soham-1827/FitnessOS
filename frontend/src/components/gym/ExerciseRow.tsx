import { X } from "lucide-react";
import type { ExerciseBlock, Overload, SetOut } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { OVERLOAD } from "@/lib/format/labels";
import { TONE_TEXT } from "@/lib/format/metric";
import { formatNumber, formatSigned } from "@/lib/format/number";
import { exerciseName, formatSet } from "@/lib/format/workout";

interface ExerciseRowProps {
  exercise: ExerciseBlock;
  /** Present only while the session is being edited. */
  onRemoveSet?: (setId: number) => void;
}

export function ExerciseRow({ exercise, onRemoveSet }: ExerciseRowProps) {
  const { sets, volume_kg: volume, overload } = exercise;
  const name = exerciseName(exercise.name);
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-6 gap-y-1 border-t border-line py-2.5 text-small first:border-t-0 @4xl:grid-cols-[11rem_minmax(0,1fr)_6rem_13rem]">
      <span>{name}</span>
      <ul aria-label={`${name} sets`} className="num col-span-2 row-start-2 flex flex-wrap gap-x-4 gap-y-1 @4xl:col-span-1 @4xl:row-start-auto">
        {sets.map((set) => (
          <li key={set.id}>
            {onRemoveSet ? (
              <button
                type="button"
                aria-label={`Remove set ${formatSet(set)}`}
                onClick={() => onRemoveSet(set.id)}
                className="inline-flex items-center gap-1 rounded-control border border-line px-2 hover:border-alert hover:text-alert"
              >
                <SetText set={set} />
                <X size={12} strokeWidth={1.5} aria-hidden />
              </button>
            ) : (
              <SetText set={set} />
            )}
          </li>
        ))}
      </ul>
      <span className="num text-right text-label">{volume > 0 && `${formatNumber(volume)} kg`}</span>
      <OverloadResult overload={overload} />
    </li>
  );
}

function SetText({ set }: { set: SetOut }) {
  return (
    <span className={cx("whitespace-nowrap", set.is_warmup && "text-label")}>
      {formatSet(set)}
      {set.rpe !== null && (
        <span className="text-micro text-label">
          {" "}
          <span className="sr-only">at RPE </span>
          <span aria-hidden>@</span>
          {formatNumber(set.rpe, 1)}
        </span>
      )}
      {set.is_warmup && <span className="font-sans text-micro"> warm-up</span>}
    </span>
  );
}

/** The word first, then the one number that explains it. */
function OverloadResult({ overload }: { overload: Overload }) {
  const { status } = overload;
  const { label, tone } = OVERLOAD[status];
  const change = explain(overload);
  return (
    <span className="col-span-2 @4xl:col-span-1">
      <span className={TONE_TEXT[tone]}>{label}</span>
      {change && <span className="num text-label"> {change}</span>}
    </span>
  );
}

function explain(overload: Overload): string | null {
  const { status, top_weight_delta_kg: weight, volume_delta_pct: volume, reps_delta: reps } = overload;
  if (status === "first") return null;
  if (weight) return `${formatSigned(weight, 2)} kg top set`;
  if (volume) return `${formatSigned(volume, 1)}% volume`;
  if (reps) return `${formatSigned(reps)} reps`;
  return null;
}

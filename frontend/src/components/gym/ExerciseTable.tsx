import { useState } from "react";
import { Button } from "@/components/ui/Button";
import type { ExerciseSummary } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { formatShortDay } from "@/lib/format/date";
import { OVERLOAD } from "@/lib/format/labels";
import { NO_DATA, TONE_TEXT } from "@/lib/format/metric";
import { formatNumber } from "@/lib/format/number";
import { exerciseName, formatSet } from "@/lib/format/workout";

interface ExerciseTableProps {
  exercises: ExerciseSummary[];
  selectedId: number;
  onSelect: (id: number) => void;
}

/** Enough for a week of training; the rest is one press away. */
const SHORT_LIST = 8;

const HEAD = "py-2 pl-4 font-normal";
const CELL = "py-2.5 pl-4 align-baseline";

/** What to lift next, for every exercise at once. Picking a row moves the charts to it. */
export function ExerciseTable({ exercises, selectedId, onSelect }: ExerciseTableProps) {
  const [showsAll, setShowsAll] = useState(false);
  const rows = showsAll ? exercises : exercises.slice(0, SHORT_LIST);
  return (
    <>
    <table className="mt-8 w-full text-left text-small">
      <caption className="sr-only">All exercises, with the last result and the next target</caption>
      <thead className="text-micro text-label">
        <tr>
          <th scope="col" className="py-2 font-normal">Exercise</th>
          <th scope="col" className={cx(HEAD, "hidden md:table-cell")}>Last done</th>
          <th scope="col" className={cx(HEAD, "hidden text-right md:table-cell")}>Best 1-rep max</th>
          <th scope="col" className={cx(HEAD, "md:pl-10")}>Last session</th>
          <th scope="col" className={cx(HEAD, "text-right")}>Next time</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((exercise) => {
          const { id, name, last_date: last, best_e1rm_kg: best, last_top_weight_kg: top, status, next_target: target } = exercise;
          const isSelected = id === selectedId;
          return (
            <tr key={id} className="border-t border-line">
              <th scope="row" className="py-2.5 align-baseline font-normal">
                <button
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => onSelect(id)}
                  className={cx("text-left underline-offset-4 hover:underline", isSelected ? "text-ink" : "text-label hover:text-ink")}
                >
                  {exerciseName(name)}
                </button>
              </th>
              <td className={cx(CELL, "num hidden md:table-cell")}>{last ? formatShortDay(last) : NO_DATA}</td>
              <td className={cx(CELL, "num hidden text-right md:table-cell")}>
                {best ? `${formatNumber(best, 1)} kg` : <span className="font-sans text-label">{top === 0 ? "Bodyweight" : NO_DATA}</span>}
              </td>
              <td className={cx(CELL, "md:pl-10", status && TONE_TEXT[OVERLOAD[status].tone])}>
                {status ? OVERLOAD[status].label : NO_DATA}
              </td>
              <td className={cx(CELL, "num text-right whitespace-nowrap")}>{target ? formatSet(target) : NO_DATA}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
    {rows.length < exercises.length && (
      <Button variant="quiet" className="mt-2" onClick={() => setShowsAll(true)}>
        Show all {exercises.length} exercises
      </Button>
    )}
    </>
  );
}

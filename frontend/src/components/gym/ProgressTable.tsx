import type { ExerciseSession } from "@/lib/api/schema";
import { formatDay } from "@/lib/format/date";
import { formatNumber } from "@/lib/format/number";

export function ProgressTable({ sessions }: { sessions: ExerciseSession[] }) {
  return (
    <details className="mt-4">
      <summary className="tap inline-flex list-none items-center text-small text-label underline-offset-4 hover:text-ink hover:underline">
        Show as a table
      </summary>
      <div className="mt-2 max-h-80 overflow-auto border-t border-line" tabIndex={0} role="group" aria-label="Sessions table">
        <table className="num w-full text-right text-small">
          <thead className="sticky top-0 bg-bg text-micro text-label">
            <tr>
              <th scope="col" className="py-2 text-left font-normal">Date</th>
              <th scope="col" className="py-2 pl-3 font-normal">Sets</th>
              <th scope="col" className="py-2 pl-3 font-normal">Top kg</th>
              <th scope="col" className="py-2 pl-3 font-normal">1RM kg</th>
              <th scope="col" className="py-2 pl-3 font-normal">Volume kg</th>
            </tr>
          </thead>
          <tbody>
            {sessions.toReversed().map((session) => (
              <tr key={session.workout_id} className="border-t border-line">
                <th scope="row" className="py-2 text-left font-normal whitespace-nowrap">{formatDay(session.date)}</th>
                <td className="py-2 pl-3">{session.working_sets}</td>
                <td className="py-2 pl-3">{formatNumber(session.top_weight_kg, 2)}</td>
                <td className="py-2 pl-3">{formatNumber(session.e1rm_kg, 1)}</td>
                <td className="py-2 pl-3">{formatNumber(session.volume_kg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

import { Prose } from "@/components/ui/Prose";
import type { Adjustment, PlannedSession, SessionPlan } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { ACTION, FOCUS, INTENSITY } from "@/lib/format/labels";
import { TONE_TEXT } from "@/lib/format/metric";

/** Changed targets are not repeated here: the rationale names them and the scales below show old against new. */
export function Recommendation({ adjustment }: { adjustment: Adjustment }) {
  const { action, headline, rationale, planned, session } = adjustment;
  const { label, tone } = ACTION[action];
  const isChanged = action !== "keep";

  return (
    <section aria-label="Recommendation" className="min-w-0 border-t border-line pt-3">
      <p className={cx("mb-4 text-small font-medium", TONE_TEXT[tone])}>{label}</p>
      <h2 className="max-w-[20ch] text-display text-pretty">
        <Prose>{headline}</Prose>
      </h2>
      {rationale && (
        <p className="mt-4 max-w-prose text-body text-label">
          <Prose>{rationale}</Prose>
        </p>
      )}

      <PlanChange planned={planned} session={session} isChanged={isChanged} />

      {session && session.steps.length > 0 && (
        <ol aria-label="Session steps" className="mt-6 border-t border-line">
          {session.steps.map((step, index) => (
            <li key={step} className="flex gap-4 border-b border-line py-3">
              <span aria-hidden className="num w-4 shrink-0 text-small leading-6 text-label">
                {index + 1}
              </span>
              <span className="min-w-0 text-body">
                <Prose>{step}</Prose>
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

const describe = (name: string, focus: PlannedSession["focus"], intensity: PlannedSession["intensity"]) =>
  [name, name === FOCUS[focus] ? null : FOCUS[focus], INTENSITY[intensity].toLowerCase()].filter(Boolean).join(", ");

interface PlanChangeProps {
  planned: PlannedSession | null;
  session: SessionPlan | null;
  isChanged: boolean;
}

/** Both sides of a change stay on the page, so it is clear what was given up. */
function PlanChange({ planned, session, isChanged }: PlanChangeProps) {
  if (!planned && !session) return null;
  return (
    <dl className="mt-6 grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1 text-body">
      {isChanged && planned && (
        <>
          <dt className="text-label">Planned</dt>
          <dd className="text-label line-through decoration-mark">
            {describe(planned.name, planned.focus, planned.intensity)}
          </dd>
        </>
      )}
      {session && (
        <>
          <dt className="text-label">{isChanged ? "Instead" : "Session"}</dt>
          <dd>
            {describe(session.name, session.focus, session.intensity)}
            {session.duration_min !== null && (
              <>
                , <span className="num text-small">{session.duration_min} min</span>
              </>
            )}
          </dd>
        </>
      )}
    </dl>
  );
}

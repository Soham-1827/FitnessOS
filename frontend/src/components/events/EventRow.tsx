import { Button } from "@/components/ui/Button";
import type { EventOut } from "@/lib/api/schema";
import { dayOf, formatCountdown, formatInstantDay, formatTime, relativeDay } from "@/lib/format/date";
import { EVENT_KIND, LEVEL } from "@/lib/format/labels";

interface EventRowProps {
  event: EventOut;
  timezone: string;
  today?: string;
  onEdit: () => void;
  onDelete: () => void;
}

export function EventRow({ event, timezone, today, onEdit, onDelete }: EventRowProps) {
  const { title, kind, starts_at: start, ends_at: end, intensity, notes, hours_until: hoursUntil } = event;
  const isOver = hoursUntil < 0 && (end === null || new Date(end) < new Date());
  return (
    <li className="grid gap-x-6 gap-y-1 py-4 first:pt-0 sm:grid-cols-[11rem_minmax(0,1fr)_auto]">
      <div className="num text-small">
        <p>
          {today ? relativeDay(dayOf(start, timezone), today) : formatInstantDay(start, timezone)}{" "}
          <time dateTime={start}>{formatTime(start, timezone)}</time>
        </p>
        {!isOver && <p className="text-label">{formatCountdown(hoursUntil)}</p>}
      </div>
      <div className="min-w-0">
        <h3 className="text-body break-words">{title}</h3>
        <p className="text-small text-label">
          {EVENT_KIND[kind]}, {LEVEL[intensity].toLowerCase()} demand
          {end && (
            <>
              , until <EndTime start={start} end={end} timezone={timezone} />
            </>
          )}
        </p>
        {notes && <p className="mt-1 max-w-prose text-small text-label">{notes}</p>}
      </div>
      <div className="flex items-start gap-4">
        <Button variant="quiet" aria-label={`Edit ${title}`} onClick={onEdit}>
          Edit
        </Button>
        <Button variant="quiet" aria-label={`Delete ${title}`} onClick={onDelete}>
          Delete
        </Button>
      </div>
    </li>
  );
}

function EndTime({ start, end, timezone }: { start: string; end: string; timezone: string }) {
  const isSameDay = dayOf(start, timezone) === dayOf(end, timezone);
  return (
    <time dateTime={end} className="num">
      {!isSameDay && `${formatInstantDay(end, timezone)} `}
      {formatTime(end, timezone)}
    </time>
  );
}

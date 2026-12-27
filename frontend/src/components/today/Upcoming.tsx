import Link from "next/link";
import { Section } from "@/components/ui/Section";
import type { EventOut } from "@/lib/api/schema";
import { dayOf, formatCountdown, formatTime, relativeDay } from "@/lib/format/date";
import { EVENT_KIND } from "@/lib/format/labels";

interface UpcomingProps {
  events: EventOut[];
  timezone: string;
  today: string;
}

export function Upcoming({ events, timezone, today }: UpcomingProps) {
  return (
    <Section
      title="Next 48 hours"
      aside={
        <Link href="/events" className="underline-offset-4 hover:text-ink hover:underline">
          All events
        </Link>
      }
    >
      {events.length === 0 ? (
        <p className="text-small text-label">
          Nothing on the calendar. Add races, flights and busy days and the plan will account for them.
        </p>
      ) : (
        <ul>
          {events.map((event) => (
            <li key={event.id} className="border-b border-line py-2 first:pt-0 last:border-b-0">
              <div className="flex items-baseline justify-between gap-4">
                <span className="min-w-0 text-body break-words">{event.title}</span>
                <span className="num shrink-0 text-small">{formatCountdown(event.hours_until)}</span>
              </div>
              <p className="text-micro text-label">
                {EVENT_KIND[event.kind]}, {relativeDay(dayOf(event.starts_at, timezone), today).toLowerCase()} at{" "}
                <time dateTime={event.starts_at} className="num">
                  {formatTime(event.starts_at, timezone)}
                </time>
              </p>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

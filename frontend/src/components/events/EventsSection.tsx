"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Empty, LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { eventsQuery, settingsQuery, todayQuery } from "@/lib/api/queries";
import type { EventOut } from "@/lib/api/schema";
import { DeleteEventDialog } from "./DeleteEventDialog";
import { EventDialog } from "./EventDialog";
import { EventRow } from "./EventRow";

type Open = { kind: "add" } | { kind: "edit"; event: EventOut } | { kind: "delete"; event: EventOut } | null;

export function EventsSection() {
  const [open, setOpen] = useState<Open>(null);
  const [showsPast, setShowsPast] = useState(false);
  const settings = useQuery(settingsQuery);
  const { data: today } = useQuery(todayQuery);
  const upcoming = useQuery(eventsQuery("upcoming"));
  const past = useQuery({ ...eventsQuery("past"), enabled: showsPast });
  const timezone = settings.data?.timezone;
  // Times mean nothing without the timezone, so the list waits for both.
  const isReady = Boolean(upcoming.data && timezone);
  const error = upcoming.error ?? settings.error;
  const retry = () => void Promise.all([upcoming.refetch(), settings.refetch()]);
  const close = () => setOpen(null);

  const rows = (events: EventOut[]) =>
    timezone && (
      <ul className="divide-y divide-line">
        {events.map((event) => (
          <EventRow
            key={event.id}
            event={event}
            timezone={timezone}
            today={today?.date}
            onEdit={() => setOpen({ kind: "edit", event })}
            onDelete={() => setOpen({ kind: "delete", event })}
          />
        ))}
      </ul>
    );

  return (
    <Section
      title="Events"
      aside={
        <Button variant="primary" onClick={() => setOpen({ kind: "add" })} disabled={!timezone}>
          Add event
        </Button>
      }
    >
      {!isReady && error && <LoadError what="events" error={error} onRetry={retry} />}
      {!isReady && !error && (
        <>
          <LoadingNote what="events" />
          <RuledSkeleton className="h-[36rem] sm:h-72" />
        </>
      )}
      {isReady && upcoming.data?.length === 0 && (
        <Empty title="No upcoming events">
          Add a race, flight, late dinner, exam or busy day. Within 48 hours of it, the daily plan makes room.
        </Empty>
      )}
      {upcoming.data && rows(upcoming.data)}

      <Button
        variant="quiet"
        className="mt-4"
        aria-expanded={showsPast}
        busy={showsPast && past.isPending && "Loading past events"}
        onClick={() => setShowsPast((shown) => !shown)}
      >
        {showsPast ? "Hide past events" : "Show past events"}
      </Button>
      {showsPast && past.data?.length === 0 && <p className="text-small text-label">No past events.</p>}
      {showsPast && past.data && <div className="mt-2">{rows(past.data)}</div>}
      {showsPast && past.error && (
        <LoadError what="past events" error={past.error} onRetry={() => void past.refetch()} />
      )}

      {timezone && open?.kind === "add" && <EventDialog timezone={timezone} onClose={close} />}
      {timezone && open?.kind === "edit" && <EventDialog timezone={timezone} event={open.event} onClose={close} />}
      {open?.kind === "delete" && <DeleteEventDialog event={open.event} onClose={close} />}
    </Section>
  );
}

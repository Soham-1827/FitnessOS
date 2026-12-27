"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Empty, LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { workoutsQuery } from "@/lib/api/queries";
import { formatNumber } from "@/lib/format/number";
import { SessionItem } from "./SessionItem";

const PAGE = 5;
/** The most the API returns at once. */
const MOST = 100;

export function SessionList({ today }: { today?: string }) {
  const [limit, setLimit] = useState(PAGE);
  const { data, error, refetch, isPlaceholderData } = useQuery(workoutsQuery(limit));
  const sessions = data?.data ?? [];
  const total = data?.meta?.total ?? sessions.length;

  return (
    <Section
      title="Sessions"
      aside={total > 0 && <span className="num text-micro">{`${formatNumber(sessions.length)} of ${formatNumber(total)}`}</span>}
    >
      {!data && error && <LoadError what="sessions" error={error} onRetry={() => void refetch()} />}
      {!data && !error && (
        <>
          <LoadingNote what="sessions" />
          <RuledSkeleton className="h-96" />
        </>
      )}
      {data && sessions.length === 0 && (
        <Empty title="No sessions yet">Gym sessions you log and workouts from your watch appear here.</Empty>
      )}
      <ul className="divide-y divide-line">
        {sessions.map((workout) => (
          <li key={workout.id} className="py-5 first:pt-0">
            <SessionItem workout={workout} today={today} />
          </li>
        ))}
      </ul>
      {sessions.length < Math.min(total, MOST) && (
        <Button busy={isPlaceholderData && "Loading"} onClick={() => setLimit((shown) => Math.min(shown + 2 * PAGE, MOST))}>
          Show older sessions
        </Button>
      )}
    </Section>
  );
}

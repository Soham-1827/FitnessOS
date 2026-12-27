"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/shell/PageHeader";
import { LoadError } from "@/components/ui/Notice";
import { todayQuery } from "@/lib/api/queries";
import type { TodayOut } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { formatLongDay } from "@/lib/format/date";
import { CheckIn } from "./CheckIn";
import { DoneToday } from "./DoneToday";
import { FirstLaunch, isFirstLaunch } from "./FirstLaunch";
import { MetricRows } from "./MetricRows";
import { Nutrition } from "./Nutrition";
import { ReadinessPanel } from "./ReadinessPanel";
import { Recommendation } from "./Recommendation";
import { StreakList } from "./StreakList";
import { Takeaways } from "./Takeaways";
import { TimezoneNotice } from "./TimezoneNotice";
import { TodaySkeleton } from "./TodaySkeleton";
import { Upcoming } from "./Upcoming";
import { useWriteTakeaways } from "./useWriteTakeaways";
import { Water } from "./Water";

export function TodayView() {
  const { data, error, refetch } = useQuery(todayQuery);
  return (
    <>
      <PageHeader title="Today" detail={data && formatLongDay(data.date)} />
      {data && <TodayContent today={data} />}
      {!data && error && <LoadError what="today" error={error} onRetry={() => void refetch()} />}
      {!data && !error && <TodaySkeleton />}
    </>
  );
}

const TWO_COLUMNS = "grid gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-y-12";

/** Water and calories sit side by side whenever their column has room for both. */
const INTAKE = "grid gap-x-12 gap-y-10 @xl:grid-cols-2";

function TodayContent({ today }: { today: TodayOut }) {
  const { briefing, timezone, date } = today;
  const [scoreBefore, setScoreBefore] = useState<number | null>(null);
  const writer = useWriteTakeaways(briefing);
  const checkIn = (
    <CheckIn
      key={date}
      date={date}
      checkin={today.checkin}
      onSaved={() => setScoreBefore(briefing.readiness.score)}
    />
  );
  const isFirst = isFirstLaunch(today);
  const intake = (
    <div className="@container min-w-0 space-y-10 lg:space-y-12">
      <div className={INTAKE}>
        <Water water={today.water} timezone={timezone} />
        <Nutrition nutrition={today.nutrition} timezone={timezone} />
      </div>
      <DoneToday workouts={today.workouts} session={briefing.adjustment.session} />
    </div>
  );

  return (
    <div className="space-y-10 lg:space-y-12">
      <TimezoneNotice timezone={timezone} />
      {isFirst ? (
        <div className={TWO_COLUMNS}>
          <FirstLaunch />
          {checkIn}
        </div>
      ) : (
        // The second row takes the slack, so a tall readiness column never pulls the left one apart.
        <div className={cx(TWO_COLUMNS, "lg:grid-rows-[auto_1fr]")}>
          <Recommendation adjustment={briefing.adjustment} />
          <div className="min-w-0 space-y-10 lg:col-start-2 lg:row-span-2">
            <ReadinessPanel readiness={briefing.readiness} scoreBefore={scoreBefore} />
            {checkIn}
          </div>
          {intake}
        </div>
      )}
      {isFirst && intake}

      {briefing.takeaways.length > 0 && !isFirst && <Takeaways briefing={briefing} writer={writer} />}

      <div className={TWO_COLUMNS}>
        {!isFirst && <MetricRows metrics={today.metrics} today={date} />}
        <div className="min-w-0 space-y-10">
          <Upcoming events={today.upcoming} timezone={timezone} today={date} />
          {!isFirst && today.streaks.length > 0 && <StreakList streaks={today.streaks} />}
        </div>
      </div>
    </div>
  );
}

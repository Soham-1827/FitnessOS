"use client";

import dynamic from "next/dynamic";
import { RuledSkeleton } from "@/components/ui/Skeleton";

/** Recharts is the heaviest thing in the app, so it arrives after the page and only where there is a chart. */
export const SeriesChart = dynamic(() => import("./SeriesChart").then((module) => module.SeriesChart), {
  ssr: false,
  loading: () => <RuledSkeleton className="h-44" />,
});

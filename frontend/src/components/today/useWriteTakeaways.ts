"use client";

import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";
import { request } from "@/lib/api/client";
import type { Briefing } from "@/lib/api/schema";

export interface TakeawayWriter {
  isWriting: boolean;
  failed: boolean;
  write: () => void;
}

// Outlives the component, so coming back to this view does not ask (and pay) again.
const requestedDays = new Set<string>();

/** With a provider configured, the first visit of the day asks it for takeaways without holding up the page. */
export function useWriteTakeaways({ date, llm_status: status }: Briefing): TakeawayWriter {
  const { mutate, isPending, isError } = useMutation({
    mutationFn: () => request("post", "/api/briefing/refresh"),
  });

  useEffect(() => {
    if (status !== "pending" || requestedDays.has(date)) return;
    requestedDays.add(date);
    mutate();
  }, [status, date, mutate]);

  return { isWriting: isPending, failed: isError, write: () => mutate() };
}

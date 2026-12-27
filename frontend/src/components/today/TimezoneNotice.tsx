"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { settingsQuery } from "@/lib/api/queries";
import { browserZone } from "@/lib/time/browserZone";
import { isSameClock } from "@/lib/time/zoned";

const DISMISSED_KEY = "fitness-os.timezone-notice.v1";

const readDismissed = () => {
  try {
    return localStorage.getItem(DISMISSED_KEY);
  } catch {
    return null;
  }
};

const rememberDismissed = (pair: string) => {
  try {
    localStorage.setItem(DISMISSED_KEY, pair);
  } catch {
    // Blocked storage only means the notice returns on the next visit.
  }
};

/**
 * Daily totals are cut at midnight in the saved timezone. If that is not where the user is, every total is quietly off.
 * Dismissing remembers this pair of zones, so a traveller is asked once per place.
 */
export function TimezoneNotice({ timezone }: { timezone: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [here] = useState(browserZone);
  const [dismissed, setDismissed] = useState(readDismissed);
  const pair = `${timezone}|${here}`;

  const adopt = useMutation({
    mutationFn: async () => {
      const settings = await client.fetchQuery({ ...settingsQuery, staleTime: 0 });
      return request("put", "/api/settings", { body: { ...settings, timezone: here } });
    },
    onSuccess: () => toast({ message: `Days now start at midnight in ${here}.` }),
    onError: (error) => toast({ failed: true, message: `Timezone not changed. ${errorMessage(error)}` }),
  });

  if (isSameClock(timezone, here) || dismissed === pair) return null;

  const dismiss = () => {
    rememberDismissed(pair);
    setDismissed(pair);
  };

  return (
    <section
      aria-label="Timezone"
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 text-small lg:mb-6"
    >
      <p>
        Days are counted in {timezone}. <span className="text-label">This browser is in {here}.</span>
      </p>
      <div className="flex gap-4">
        <Button variant="link" busy={adopt.isPending && "Changing"} onClick={() => adopt.mutate()}>
          Use {here}
        </Button>
        <Button variant="quiet" onClick={dismiss}>
          Keep {timezone}
        </Button>
      </div>
    </section>
  );
}

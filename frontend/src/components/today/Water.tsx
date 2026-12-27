"use client";

import { Button } from "@/components/ui/Button";
import { Scale } from "@/components/ui/Scale";
import { Section } from "@/components/ui/Section";
import type { WaterToday } from "@/lib/api/schema";
import { useAddWater, useRemoveWater } from "@/lib/api/useWater";
import { formatTime } from "@/lib/format/date";
import { formatNumber, plural } from "@/lib/format/number";
import { EntryList, EntryRow } from "./EntryList";
import { goalScale, Reading } from "./Reading";

const AMOUNTS = [250, 500];

export function Water({ water, timezone }: { water: WaterToday; timezone: string }) {
  const { progress, logs } = water;
  const add = useAddWater();
  const remove = useRemoveWater();

  return (
    <Section title="Water">
      <Reading progress={progress} unit="ml" />
      <Scale label="Water" tone={progress.remaining === 0 ? "good" : "neutral"} {...goalScale(progress, "ml")} />
      <div className="mt-5 flex gap-2">
        {AMOUNTS.map((amount) => (
          <Button
            key={amount}
            aria-label={`Add ${amount} ml`}
            className="num flex-1 sm:flex-none sm:px-5"
            onClick={() => add.mutate(amount)}
          >
            +{amount} ml
          </Button>
        ))}
      </div>
      {logs.length > 0 && (
        <EntryList summary={plural(logs.length, "entry", "entries")}>
          {logs.map(({ id, logged_at: at, amount_ml: amount }) => (
            <EntryRow
              key={id}
              time={formatTime(at, timezone)}
              removeLabel={`Remove ${amount} ml at ${formatTime(at, timezone)}`}
              onRemove={id > 0 ? () => remove.mutate(id) : undefined}
            >
              <span className="num">{formatNumber(amount)} ml</span>
            </EntryRow>
          ))}
        </EntryList>
      )}
    </Section>
  );
}

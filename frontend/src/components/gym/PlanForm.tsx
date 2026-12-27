"use client";

import { useMutation } from "@tanstack/react-query";
import { Button } from "@/components/ui/Button";
import { CONTROL } from "@/components/ui/Field";
import { Section } from "@/components/ui/Section";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorHints, errorMessage } from "@/lib/api/errors";
import type { Focus, Intensity, PlannedSession } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { WEEKDAYS } from "@/lib/format/date";
import { FOCUS, INTENSITY, options } from "@/lib/format/labels";

const FOCUSES = options(FOCUS);
const INTENSITIES = options(INTENSITY);

interface PlanFormProps {
  draft: PlannedSession[];
  onChange: (plan: PlannedSession[]) => void;
  onClose: () => void;
}

export function PlanForm({ draft, onChange, onClose }: PlanFormProps) {
  const toast = useToast();
  const save = useMutation({
    mutationFn: (plan: PlannedSession[]) => request("put", "/api/plan", { body: plan }),
    onSuccess: () => {
      onClose();
      toast({ message: "Weekly plan saved." });
    },
  });
  const nameless = draft.find(({ name }) => !name.trim());
  const set = (weekday: number, change: Partial<PlannedSession>) =>
    onChange(draft.map((day) => (day.weekday === weekday ? { ...day, ...change } : day)));

  return (
    <Section title="Weekly plan">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!nameless) save.mutate(draft);
        }}
      >
        <ol className="space-y-3">
          {draft.map(({ weekday, name, focus, intensity }) => {
            const day = WEEKDAYS[weekday] ?? "";
            return (
              <li key={weekday} className="grid grid-cols-2 items-center gap-2 sm:grid-cols-[7rem_minmax(0,1fr)_10rem_10rem]">
                <span className="col-span-2 text-small text-label sm:col-span-1">{day}</span>
                <input
                  aria-label={`${day} session`}
                  aria-invalid={!name.trim() || undefined}
                  value={name}
                  maxLength={120}
                  onChange={(event) => set(weekday, { name: event.target.value })}
                  className={cx(CONTROL, "col-span-2 sm:col-span-1")}
                />
                <select
                  aria-label={`${day} focus`}
                  value={focus}
                  onChange={(event) => set(weekday, { focus: event.target.value as Focus })}
                  className={CONTROL}
                >
                  <Options options={FOCUSES} />
                </select>
                <select
                  aria-label={`${day} intensity`}
                  value={intensity}
                  onChange={(event) => set(weekday, { intensity: event.target.value as Intensity })}
                  className={CONTROL}
                >
                  <Options options={INTENSITIES} />
                </select>
              </li>
            );
          })}
        </ol>
        <div className="mt-6 flex flex-wrap items-center gap-2">
          <Button type="submit" variant="primary" busy={save.isPending && "Saving"}>
            Save plan
          </Button>
          <Button onClick={onClose}>Cancel</Button>
          <p role="alert" className="ml-2 text-small text-alert">
            {nameless && `Give ${WEEKDAYS[nameless.weekday]} a name, for example Rest.`}
            {save.isError && `Not saved. ${[errorMessage(save.error), ...errorHints(save.error)].join(" ")}`}
          </p>
        </div>
      </form>
    </Section>
  );
}

function Options({ options: items }: { options: { value: string; label: string }[] }) {
  return items.map(({ value, label }) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}

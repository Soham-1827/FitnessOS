"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Choice } from "@/components/ui/Choice";
import { Section } from "@/components/ui/Section";
import { request } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import type { CheckinOut } from "@/lib/api/schema";

const SCORES = [1, 2, 3, 4, 5].map((value) => ({ value, label: String(value) }));

const QUESTIONS = [
  { key: "energy", label: "Energy", ends: ["drained", "full"] },
  { key: "soreness", label: "Soreness", ends: ["none", "very sore"] },
  { key: "adherence", label: "Adherence", ends: ["off plan", "on plan"] },
] as const;

type Key = (typeof QUESTIONS)[number]["key"];
type Answers = Record<Key, number | null>;

const EMPTY: Answers = { energy: null, soreness: null, adherence: null };

interface CheckInProps {
  date: string;
  checkin: CheckinOut | null;
  onSaved: () => void;
}

export function CheckIn({ date, checkin, onSaved }: CheckInProps) {
  const [draft, setDraft] = useState<Answers | null>(null);
  const [isIncomplete, setIsIncomplete] = useState(false);
  const save = useMutation({
    mutationFn: async (body: Record<Key, number>) =>
      (await request("put", "/api/checkins/{day}", { params: { day: date }, body: { ...body, notes: checkin?.notes } }))
        .data,
    onMutate: onSaved,
    onSuccess: () => setDraft(null),
  });

  if (checkin && !draft) {
    return (
      <Section
        title="Check-in"
        aside={
          <Button variant="quiet" onClick={() => setDraft(answersOf(checkin))}>
            Edit check-in
          </Button>
        }
      >
        <dl className="grid grid-cols-3 gap-4">
          {QUESTIONS.map(({ key, label }) => (
            <div key={key}>
              <dt className="text-small text-label">{label}</dt>
              <dd className="num text-title">
                {checkin[key]}
                <span className="text-micro text-label"> of 5</span>
              </dd>
            </div>
          ))}
        </dl>
      </Section>
    );
  }

  const answers = draft ?? EMPTY;
  const missing = QUESTIONS.filter(({ key }) => answers[key] === null).map(({ label }) => label.toLowerCase());

  const submit = () => {
    const { energy, soreness, adherence } = answers;
    if (energy === null || soreness === null || adherence === null) {
      setIsIncomplete(true);
      return;
    }
    save.mutate({ energy, soreness, adherence });
  };

  return (
    <Section title="Check-in">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        {QUESTIONS.map(({ key, label, ends }) => (
          <Choice
            key={key}
            legend={label}
            name={`checkin-${key}`}
            options={SCORES}
            value={answers[key]}
            onChange={(value) => setDraft({ ...answers, [key]: value })}
            ends={ends}
            mono
          />
        ))}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" busy={save.isPending && "Saving"}>
            Save check-in
          </Button>
          {checkin && (
            <Button variant="quiet" onClick={() => setDraft(null)}>
              Cancel
            </Button>
          )}
          <p role="alert" className="text-small text-alert">
            {isIncomplete && missing.length > 0 && `Still to answer: ${missing.join(", ")}.`}
            {save.isError && `Not saved. ${errorMessage(save.error)}`}
          </p>
        </div>
      </form>
    </Section>
  );
}

function answersOf({ energy, soreness, adherence }: CheckinOut): Answers {
  return { energy, soreness, adherence };
}

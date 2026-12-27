"use client";

import { X } from "lucide-react";
import { useEffect, useRef, type KeyboardEvent } from "react";
import { CONTROL } from "@/components/ui/Field";
import { IconButton } from "@/components/ui/IconButton";
import { cx } from "@/lib/cx";
import type { Errors, SetDraft } from "./draft";

export const SET_COLUMNS =
  "grid grid-cols-[1.25rem_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_3.25rem_2rem] items-center gap-2";

const FIELDS = [
  { key: "reps", label: "Reps", inputMode: "numeric", step: 1 },
  { key: "weight", label: "Weight in kg", inputMode: "decimal", step: "any" },
  { key: "rpe", label: "RPE", inputMode: "decimal", step: 0.5 },
] as const;

interface SetFieldsProps {
  number: number;
  set: SetDraft;
  errors: Errors;
  isFocused: boolean;
  onChange: (set: SetDraft) => void;
  onEnter: () => void;
  onRemove?: () => void;
}

export function SetFields({ number, set, errors, isFocused, onChange, onEnter, onRemove }: SetFieldsProps) {
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isFocused) return;
    first.current?.focus();
    first.current?.select();
  }, [isFocused]);

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Enter" || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    onEnter();
  };

  const messages = FIELDS.map(({ key }) => errors[`${set.id}.${key}`]).filter(Boolean);
  const noteId = `set-${set.id}-note`;

  return (
    <div>
      <div className={SET_COLUMNS}>
        <span className="num text-small text-label">{number}</span>
        {FIELDS.map(({ key, label, inputMode, step }) => (
          <input
            key={key}
            ref={key === "reps" ? first : undefined}
            type="number"
            min={0}
            step={step}
            inputMode={inputMode}
            aria-label={`${label}, set ${number}`}
            aria-invalid={errors[`${set.id}.${key}`] ? true : undefined}
            aria-describedby={messages.length > 0 ? noteId : undefined}
            value={set[key]}
            onChange={(event) => onChange({ ...set, [key]: event.target.value })}
            onKeyDown={onKeyDown}
            className={cx(CONTROL, "num")}
          />
        ))}
        <span className="flex justify-center">
          <input
            type="checkbox"
            aria-label={`Warm-up, set ${number}`}
            checked={set.isWarmup}
            onChange={(event) => onChange({ ...set, isWarmup: event.target.checked })}
            className="size-5 cursor-pointer accent-ink"
          />
        </span>
        {onRemove ? <IconButton icon={X} label={`Remove set ${number}`} onClick={onRemove} className="w-8" /> : <span />}
      </div>
      {messages.length > 0 && (
        <p id={noteId} className="mt-1 pl-7 text-micro text-alert">
          {messages.join(". ")}
        </p>
      )}
    </div>
  );
}

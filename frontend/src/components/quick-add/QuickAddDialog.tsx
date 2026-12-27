"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { ApiError, errorHints, errorMessage } from "@/lib/api/errors";
import { quickAddPreviewQuery } from "@/lib/api/queries";
import type { EntryRef } from "@/lib/api/schema";
import { cx } from "@/lib/cx";

const PREVIEW_DELAY_MS = 180;
const MAX_LENGTH = 300;

const EXAMPLES = ["drank 500ml water", "ate chicken rice bowl 650 cal 45g protein", "bench press 3x10 80kg"];

const notUnderstood = (error: unknown) => error instanceof ApiError && error.code === "not_understood";

function useUndo() {
  const toast = useToast();
  return useMutation({
    mutationFn: (ref: EntryRef) => request("post", "/api/quick-add/undo", { body: ref }),
    onSuccess: () => toast({ message: "Entry removed." }),
    onError: (error) => toast({ failed: true, message: `Could not undo. ${errorMessage(error)}` }),
  });
}

function useDebounced(delay: number) {
  const [value, setValue] = useState("");
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const update = (next: string) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setValue(next), delay);
  };
  return [value, update] as const;
}

export function QuickAddDialog({ onClose }: { onClose: () => void }) {
  const toast = useToast();
  const undo = useUndo();
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [settled, settle] = useDebounced(PREVIEW_DELAY_MS);
  const phrase = text.trim();

  const preview = useQuery({
    ...quickAddPreviewQuery(settled),
    enabled: settled.length > 0,
    placeholderData: keepPreviousData,
  });
  const save = useMutation({
    mutationFn: async (value: string) => (await request("post", "/api/quick-add", { body: { text: value } })).data,
    onSuccess: ({ entry, ref }) => {
      onClose();
      toast({ message: `Logged: ${entry.summary}`, action: { label: "Undo", run: () => undo.mutate(ref) } });
    },
  });

  const change = (value: string) => {
    setText(value);
    settle(value.trim());
    if (save.isError) save.reset();
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (phrase && !save.isPending) save.mutate(phrase);
  };

  const fill = (example: string) => {
    change(example);
    input.current?.focus();
  };

  const error = save.error ?? (phrase ? preview.error : null);
  const hints = errorHints(error);

  return (
    <Dialog title="Quick add" hideTitle onClose={onClose}>
      <form onSubmit={submit}>
        <div className="flex items-center gap-2 border-b border-line pb-3 sm:px-4 sm:py-3">
          <input
            ref={input}
            data-autofocus
            value={text}
            maxLength={MAX_LENGTH}
            onChange={(event) => change(event.target.value)}
            aria-label="What did you do?"
            aria-describedby="quick-add-result"
            placeholder="What did you do?"
            autoComplete="off"
            enterKeyHint="done"
            className="h-11 min-w-0 flex-1 bg-transparent text-title outline-none"
          />
          <Button variant="quiet" className="px-2" onClick={onClose}>
            Close
          </Button>
        </div>

        <div className="pt-4 sm:px-4 sm:pb-4">
          <div className="flex min-h-11 items-center justify-between gap-4">
            <p id="quick-add-result" role="status" aria-label="Preview" className="min-w-0 text-body">
              <PreviewText
                phrase={phrase}
                summary={preview.data?.entry.summary}
                catchingUp={settled !== phrase || preview.isPlaceholderData}
                error={error}
                saveFailed={save.isError}
              />
            </p>
            <Button type="submit" variant="primary" busy={save.isPending && "Saving"} disabled={!phrase}>
              Save entry
            </Button>
          </div>
          {(!phrase || notUnderstood(error)) && (
            <Examples phrases={hints.length > 0 ? hints : EXAMPLES} onPick={fill} />
          )}
        </div>
      </form>
    </Dialog>
  );
}

interface PreviewTextProps {
  phrase: string;
  summary: string | undefined;
  /** The summary still belongs to what was typed a moment ago. */
  catchingUp: boolean;
  error: unknown;
  saveFailed: boolean;
}

function PreviewText({ phrase, summary, catchingUp, error, saveFailed }: PreviewTextProps) {
  if (!phrase) return <span className="text-label">Type it the way you would say it, or start from an example.</span>;
  if (error && notUnderstood(error)) {
    return (
      <span className={saveFailed ? "text-alert" : "text-label"}>
        {saveFailed ? `Not saved. ${errorMessage(error)}` : "Not clear yet. These work:"}
      </span>
    );
  }
  if (error) {
    return (
      <span className="text-alert">
        {saveFailed && "Not saved. "}
        {errorMessage(error)}
      </span>
    );
  }
  if (!summary) return <span className="text-label">Reading</span>;
  return <span className={cx("num text-small", catchingUp ? "text-label" : "text-ink")}>{summary}</span>;
}

function Examples({ phrases, onPick }: { phrases: readonly string[]; onPick: (phrase: string) => void }) {
  return (
    <ul aria-label="Examples" className="mt-3 border-t border-line">
      {phrases.map((phrase) => (
        <li key={phrase} className="border-b border-line last:border-b-0">
          <button
            type="button"
            onClick={() => onPick(phrase)}
            className="tap w-full py-2 text-left text-small text-label transition-colors duration-[120ms] hover:text-ink"
          >
            {phrase}
          </button>
        </li>
      ))}
    </ul>
  );
}

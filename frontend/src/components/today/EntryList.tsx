"use client";

import { ChevronRight, X } from "lucide-react";
import type { ReactNode } from "react";
import { IconButton } from "@/components/ui/IconButton";

interface EntryListProps {
  /** For example "4 entries". */
  summary: string;
  children: ReactNode;
}

/** Today's log, folded away until someone needs to correct it. */
export function EntryList({ summary, children }: EntryListProps) {
  return (
    <details className="group mt-6">
      <summary className="tap inline-flex list-none items-center gap-1 text-small text-label transition-colors duration-[120ms] hover:text-ink">
        <ChevronRight
          size={14}
          strokeWidth={1.5}
          aria-hidden
          className="transition-transform duration-[120ms] group-open:rotate-90"
        />
        {summary}
      </summary>
      <ul className="mt-1 border-t border-line">{children}</ul>
    </details>
  );
}

interface EntryRowProps {
  time: string;
  children: ReactNode;
  removeLabel: string;
  onRemove?: () => void;
}

export function EntryRow({ time, children, removeLabel, onRemove }: EntryRowProps) {
  return (
    <li className="flex min-h-11 items-center gap-4 border-b border-line text-small">
      <time className="num shrink-0 text-label">{time}</time>
      <span className="min-w-0 flex-1 py-2">{children}</span>
      {onRemove && <IconButton icon={X} label={removeLabel} onClick={onRemove} />}
    </li>
  );
}

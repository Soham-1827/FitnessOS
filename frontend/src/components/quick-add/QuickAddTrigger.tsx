"use client";

import { useSyncExternalStore } from "react";
import { preloadQuickAdd, useOpenQuickAdd } from "./QuickAddProvider";

const neverChanges = () => () => undefined;
const isApple = () => /Mac|iPhone|iPad/.test(navigator.platform);

export function QuickAddTrigger() {
  const open = useOpenQuickAdd();
  const apple = useSyncExternalStore(neverChanges, isApple, () => false);
  return (
    <button
      type="button"
      onClick={open}
      onPointerEnter={preloadQuickAdd}
      onFocus={preloadQuickAdd}
      aria-label="Quick add"
      aria-keyshortcuts="Meta+K Control+K"
      className="tap flex w-full items-center justify-between gap-3 rounded-control border border-line border-b-mark bg-surface px-3 text-small text-label transition-colors duration-[120ms] hover:border-b-ink hover:text-ink sm:w-80"
    >
      <span className="truncate">Log water, food, sets or a run</span>
      <kbd aria-hidden className="num hidden text-micro sm:inline">
        {apple ? "⌘K" : "Ctrl K"}
      </kbd>
    </button>
  );
}

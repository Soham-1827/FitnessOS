"use client";

import dynamic from "next/dynamic";
import { createContext, use, useCallback, useEffect, useState, type ReactNode } from "react";

const loadDialog = () => import("./QuickAddDialog").then((module) => module.QuickAddDialog);
const QuickAddDialog = dynamic(loadDialog);

/** Fetches the dialog as soon as it looks likely to be wanted. A failed attempt is tried again on opening. */
export const preloadQuickAdd = () => void loadDialog().catch(() => undefined);

const QuickAddContext = createContext<(() => void) | null>(null);

export function useOpenQuickAdd(): () => void {
  const open = use(QuickAddContext);
  if (!open) throw new Error("useOpenQuickAdd needs a QuickAddProvider above it.");
  return open;
}

export function QuickAddProvider({ children }: { children: ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  const open = useCallback(() => setIsOpen(true), []);
  const close = useCallback(() => setIsOpen(false), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      // Cmd or Ctrl comes down before K does, which is enough of a head start.
      if (event.key === "Meta" || event.key === "Control") preloadQuickAdd();
      if (!(event.metaKey || event.ctrlKey) || event.shiftKey || event.altKey) return;
      if (event.key.toLowerCase() !== "k") return;
      event.preventDefault();
      // Never on top of another dialog, such as a half-filled workout.
      if (!document.querySelector("dialog[open]")) open();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <QuickAddContext value={open}>
      {children}
      {isOpen && <QuickAddDialog onClose={close} />}
    </QuickAddContext>
  );
}

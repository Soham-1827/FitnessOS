"use client";

import { X } from "lucide-react";
import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { cx } from "@/lib/cx";
import { Button } from "./Button";
import { IconButton } from "./IconButton";

const VISIBLE_MS = 10_000;

interface ToastContent {
  message: string;
  failed?: boolean;
  action?: { label: string; run: () => void };
}

type ShowToast = (toast: ToastContent) => void;

const ToastContext = createContext<ShowToast | null>(null);

export function useToast(): ShowToast {
  const show = use(ToastContext);
  if (!show) throw new Error("useToast needs a ToastProvider above it.");
  return show;
}

const isTyping = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));

export function ToastProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<{ id: number; toast: ToastContent } | null>(null);
  const show = useCallback<ShowToast>((toast) => setCurrent((last) => ({ id: (last?.id ?? 0) + 1, toast })), []);
  const dismiss = useCallback(() => setCurrent(null), []);

  return (
    <ToastContext value={useMemo(() => show, [show])}>
      {children}
      <section
        aria-label="Notifications"
        className="pointer-events-none fixed inset-x-0 bottom-0 z-20 flex justify-center p-4 lg:pl-52"
      >
        <div aria-live="polite" aria-atomic="true" className="flex w-full justify-center">
          {current && <ToastCard key={current.id} toast={current.toast} onDismiss={dismiss} />}
        </div>
      </section>
    </ToastContext>
  );
}

function ToastCard({ toast, onDismiss }: { toast: ToastContent; onDismiss: () => void }) {
  const [held, setHeld] = useState(false);
  const { action, failed, message } = toast;

  const act = useCallback(() => {
    onDismiss();
    action?.run();
  }, [action, onDismiss]);

  useEffect(() => {
    if (held) return;
    const timer = window.setTimeout(onDismiss, VISIBLE_MS);
    return () => window.clearTimeout(timer);
  }, [held, onDismiss]);

  useEffect(() => {
    if (action?.label !== "Undo") return;
    const onKey = (event: KeyboardEvent) => {
      if (!(event.metaKey || event.ctrlKey) || event.shiftKey || event.key.toLowerCase() !== "z") return;
      if (isTyping(event.target)) return;
      event.preventDefault();
      act();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [act, action]);

  return (
    <div
      onMouseEnter={() => setHeld(true)}
      onMouseLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={() => setHeld(false)}
      className={cx(
        "arrive pointer-events-auto flex max-w-lg items-center gap-3 rounded-control border bg-surface py-1 pr-1 pl-4",
        failed ? "border-alert" : "border-mark",
      )}
    >
      <p className="min-w-0 py-1.5 text-small">{message}</p>
      {action && (
        <Button variant="link" className="px-2" onClick={act}>
          {action.label}
        </Button>
      )}
      <IconButton icon={X} label="Dismiss" onClick={onDismiss} />
    </div>
  );
}

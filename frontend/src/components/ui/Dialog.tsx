"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import { cx } from "@/lib/cx";
import { IconButton } from "./IconButton";

const WIDTH = { narrow: "sm:max-w-md", medium: "sm:max-w-xl", wide: "sm:max-w-3xl" } as const;

interface DialogProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  width?: keyof typeof WIDTH;
  /** Keeps the title for screen readers only. */
  hideTitle?: boolean;
}

/**
 * Native modal dialog. The browser makes the page behind it inert, closes it on Escape and gives focus back to the
 * element that opened it. Render it only while it is open. Put `data-autofocus` on the field to start in.
 */
export function Dialog({ title, onClose, children, width = "medium", hideTitle = false }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const opener = document.activeElement;
    if (!dialog.open) dialog.showModal();
    dialog.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      className={cx(
        "arrive m-0 max-h-dvh w-full max-w-none overflow-y-auto border border-line bg-surface p-0 text-ink",
        "sm:mx-auto sm:mt-[12vh] sm:max-h-[80vh] sm:rounded-dialog",
        WIDTH[width],
      )}
    >
      <div className={cx("p-4", hideTitle ? "sm:p-0" : "sm:p-6")}>
        <header className={hideTitle ? "sr-only" : "mb-6 flex items-start justify-between gap-4"}>
          <h2 id={titleId} className="text-title">
            {title}
          </h2>
          {!hideTitle && <IconButton icon={X} label="Close" onClick={onClose} className="-mt-1 -mr-1" />}
        </header>
        {children}
      </div>
    </dialog>
  );
}

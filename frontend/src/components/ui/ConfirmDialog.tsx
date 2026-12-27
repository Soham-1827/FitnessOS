"use client";

import type { ReactNode } from "react";
import { errorMessage } from "@/lib/api/errors";
import { Button } from "./Button";
import { Dialog } from "./Dialog";

interface ConfirmDialogProps {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  busyLabel: string;
  busy: boolean;
  error: unknown;
  onConfirm: () => void;
  onClose: () => void;
}

export function ConfirmDialog(props: ConfirmDialogProps) {
  const { title, children, confirmLabel, busyLabel, busy, error, onConfirm, onClose } = props;
  return (
    <Dialog title={title} onClose={onClose} width="narrow">
      <div className="text-body text-label">{children}</div>
      {error !== null && error !== undefined && (
        <p role="alert" className="mt-4 text-small text-alert">
          {errorMessage(error)}
        </p>
      )}
      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="danger" busy={busy && busyLabel} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </Dialog>
  );
}

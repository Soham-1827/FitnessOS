import type { ReactNode } from "react";
import { errorMessage } from "@/lib/api/errors";
import { Button } from "./Button";

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="py-2 text-body">
      <p>{title}</p>
      {children && <div className="mt-1 max-w-prose text-small text-label">{children}</div>}
    </div>
  );
}

interface LoadErrorProps {
  what: string;
  error: unknown;
  onRetry: () => void;
}

export function LoadError({ what, error, onRetry }: LoadErrorProps) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2">
      <p className="text-body">
        Could not load {what}. <span className="text-label">{errorMessage(error)}</span>
      </p>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}

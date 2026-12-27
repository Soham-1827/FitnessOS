import type { ButtonHTMLAttributes, Ref } from "react";
import { cx } from "@/lib/cx";

type Variant = "primary" | "secondary" | "quiet" | "link" | "danger";

const VARIANT: Record<Variant, string> = {
  primary: "border border-ink bg-ink px-3 text-bg hover:border-label hover:bg-label active:opacity-80",
  secondary: "border border-line px-3 text-ink hover:border-mark hover:bg-raised active:bg-line",
  quiet: "px-0 text-label underline-offset-4 hover:text-ink hover:underline",
  link: "px-0 text-ink underline decoration-mark underline-offset-4 hover:decoration-ink",
  danger: "border border-line px-3 text-alert hover:border-alert active:bg-raised",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  /** Replaces the label and blocks a second press, without moving focus. */
  busy?: string | false;
  ref?: Ref<HTMLButtonElement>;
}

export function Button({ variant = "secondary", busy = false, className, children, onClick, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      aria-disabled={busy ? true : undefined}
      onClick={busy ? (event) => event.preventDefault() : onClick}
      className={cx(
        "tap inline-flex shrink-0 items-center justify-center gap-2 rounded-control text-small font-medium",
        "whitespace-nowrap transition-colors duration-[120ms] disabled:opacity-50",
        VARIANT[variant],
        busy && "opacity-60",
        className,
      )}
      {...rest}
    >
      {busy || children}
    </button>
  );
}

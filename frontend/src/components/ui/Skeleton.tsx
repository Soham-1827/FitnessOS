import { cx } from "@/lib/cx";

/** Same size as what replaces it. The page says "Loading" once, so these stay silent. */
export function Skeleton({ className }: { className: string }) {
  return <div aria-hidden className={cx("skeleton rounded-control", className)} />;
}

/** For tables, lists and charts, where a solid block would promise the wrong shape. */
export function RuledSkeleton({ className }: { className: string }) {
  return <div aria-hidden className={cx("ruled w-full", className)} />;
}

export function LoadingNote({ what }: { what: string }) {
  return (
    <p role="status" className="sr-only">
      Loading {what}
    </p>
  );
}

import { useId, type ReactNode } from "react";
import { cx } from "@/lib/cx";

interface SectionProps {
  title: string;
  /** Right side of the heading line: a control, a count or a date. */
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}

/** A hairline, a heading, content. Rows inside lay themselves out by its width, not the window's. */
export function Section({ title, aside, children, className, id }: SectionProps) {
  const headingId = useId();
  return (
    <section id={id} aria-labelledby={headingId} className={cx("@container min-w-0 scroll-mt-6 border-t border-line pt-3", className)}>
      <header className="mb-5 flex min-h-8 items-center justify-between gap-4">
        <h2 id={headingId} className="text-body font-medium">
          {title}
        </h2>
        {aside && <div className="flex items-center gap-4 text-small text-label">{aside}</div>}
      </header>
      {children}
    </section>
  );
}

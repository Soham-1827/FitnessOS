"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cx } from "@/lib/cx";

const VIEWS = [
  { href: "/today", label: "Today" },
  { href: "/gym", label: "Gym" },
  { href: "/trends", label: "Trends" },
  { href: "/events", label: "Events & Goals" },
] as const;

/** A column in the sidebar, a row in the top bar. The current view carries the same needle as the scales. */
export function Nav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Views">
      <ul className="flex justify-between gap-x-4 sm:justify-start sm:gap-x-6 lg:flex-col lg:gap-0">
        {VIEWS.map(({ href, label }) => {
          const isCurrent = pathname.startsWith(href);
          return (
            <li key={href} className="lg:-ml-5">
              <Link
                href={href}
                aria-current={isCurrent ? "page" : undefined}
                className={cx(
                  "relative flex h-11 items-center text-small whitespace-nowrap transition-colors duration-[120ms] lg:h-8 lg:pl-5",
                  "after:absolute after:inset-x-0 after:bottom-0 after:h-0.5",
                  "lg:after:inset-x-auto lg:after:inset-y-1.5 lg:after:left-0 lg:after:h-auto lg:after:w-0.5",
                  isCurrent ? "font-medium text-ink after:bg-ink" : "text-label hover:text-ink",
                )}
              >
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

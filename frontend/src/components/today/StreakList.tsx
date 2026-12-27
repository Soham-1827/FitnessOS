import { Section } from "@/components/ui/Section";
import type { Streak } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { formatNumber } from "@/lib/format/number";

/** Days in a row on target. */
export function StreakList({ streaks }: { streaks: Streak[] }) {
  return (
    <Section title="Streaks" aside={<span className="text-micro">Days in a row, best</span>}>
      <dl>
        {streaks.map(({ key, label, current, best }) => (
          <div key={key} className="flex items-baseline justify-between gap-4 border-b border-line py-2 first:pt-0 last:border-b-0">
            <dt className="min-w-0 text-small">{label}</dt>
            <dd className="num shrink-0 text-small">
              <span className={cx(current === 0 && "text-label")}>{formatNumber(current)}</span>
              <span className="ml-3 inline-block min-w-6 text-right text-label">
                <span className="sr-only">best </span>
                {formatNumber(best)}
              </span>
            </dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}

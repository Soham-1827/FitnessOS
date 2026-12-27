import { ArrowDown, ArrowRight, ArrowUp } from "lucide-react";
import type { Direction, MetricName, Tone } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { DIRECTION_WORD, formatDelta, NO_DATA, TONE_TEXT, TONE_WORD } from "@/lib/format/metric";

const ARROW = { up: ArrowUp, down: ArrowDown, flat: ArrowRight } as const;

interface DeltaProps {
  metric: MetricName;
  delta: number | null;
  direction: Direction | null;
  tone: Tone;
}

/** The arrow says which way, the word says whether that is good. Colour repeats the word. */
export function Delta({ metric, delta, direction, tone }: DeltaProps) {
  if (delta === null || direction === null) return <span className="text-label">{NO_DATA}</span>;
  const Arrow = ARROW[direction];
  return (
    <span className="inline-flex items-baseline gap-1.5 whitespace-nowrap">
      <Arrow size={12} strokeWidth={2} aria-hidden className={cx("translate-y-px self-center", TONE_TEXT[tone])} />
      {direction === "flat" ? (
        <span>{DIRECTION_WORD.flat}</span>
      ) : (
        <>
          <span className="sr-only">{DIRECTION_WORD[direction]}</span>
          <span className="num text-ink">{formatDelta(metric, delta)}</span>
        </>
      )}
      {TONE_WORD[tone] && <span className={cx("text-micro", TONE_TEXT[tone])}>{TONE_WORD[tone]}</span>}
    </span>
  );
}

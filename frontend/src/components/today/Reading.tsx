import type { Progress } from "@/lib/api/schema";
import { formatNumber } from "@/lib/format/number";

interface ReadingProps {
  progress: Progress;
  unit: string;
}

/** "1,250 of 3,000 ml", with the usual target when today's differs from it. */
export function Reading({ progress, unit }: ReadingProps) {
  const { value, target, base_target: usual, remaining } = progress;
  const isAdjusted = target !== usual;
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <p className="num text-small text-label">
        <span className="text-reading text-ink">{formatNumber(value)}</span> of {formatNumber(target)} {unit}
      </p>
      <p className="text-small text-label">
        {isAdjusted && (
          <>
            Usually <span className="num">{formatNumber(usual)}</span>.{" "}
          </>
        )}
        {remaining > 0 ? (
          <>
            <span className="num text-ink">{formatNumber(remaining)}</span> to go
          </>
        ) : (
          <TargetReached value={value} target={target} />
        )}
      </p>
    </div>
  );
}

function TargetReached({ value, target }: { value: number; target: number }) {
  return value > target ? "Past the target" : "Target reached";
}

/** The dial runs to whichever is furthest: the target, the usual target or the value itself. */
export function goalScale(progress: Progress, unit: string) {
  const { value, target, base_target: usual } = progress;
  return {
    value,
    max: Math.max(value, target, usual),
    targets: target === usual ? [{ at: target }] : [{ at: target }, { at: usual }],
    valueText: `${formatNumber(value)} of ${formatNumber(target)} ${unit}`,
  };
}

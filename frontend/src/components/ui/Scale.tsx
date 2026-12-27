import type { Tone } from "@/lib/api/schema";
import { cx } from "@/lib/cx";

export interface ScaleTick {
  at: number;
  label?: string;
}

interface ScaleProps {
  label: string;
  value: number | null;
  /** Read out instead of the bare number, for example "1,250 of 2,500 ml". */
  valueText: string;
  max: number;
  targets?: readonly ScaleTick[];
  tone?: Tone;
  size?: "regular" | "small";
}

const STROKE: Record<Tone, string> = {
  good: "bg-good",
  caution: "bg-caution",
  alert: "bg-alert",
  neutral: "bg-ink",
};

const DIVISIONS = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100];

const SIZE = {
  regular: { box: "h-6", minor: "h-1.5", major: "h-3.5", needle: "h-5" },
  small: { box: "h-4", minor: "h-1", major: "h-2.5", needle: "h-3.5" },
} as const;

const place = (value: number, max: number) => (max <= 0 ? 0 : Math.min(100, Math.max(0, (value / max) * 100)));

/** Slides a tick by its own width as it nears the end, so the last one stays inside the scale. */
const hang = (at: number) => ({ left: `${at}%`, transform: `translateX(-${at}%)` });

/** A ruled line read like a dial: ticks every 10%, a fill, a needle, and taller ticks for targets. */
export function Scale({ label, value, valueText, max, targets = [], tone = "neutral", size = "regular" }: ScaleProps) {
  const dims = SIZE[size];
  const position = value === null ? null : place(value, max);
  const labelled = targets.filter((target) => target.label);

  return (
    <div>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={Math.round(max)}
        aria-valuenow={value === null ? undefined : Math.round(value)}
        aria-valuetext={valueText}
        className={cx("relative w-full overflow-x-clip", dims.box)}
      >
        <span className="absolute inset-x-0 bottom-0 h-px bg-line" />
        {DIVISIONS.map((at) => (
          <span key={at} className={cx("absolute bottom-0 w-px bg-line", dims.minor)} style={hang(at)} />
        ))}
        {targets.map((target) => (
          <span
            key={`${target.at}-${target.label ?? ""}`}
            className={cx("absolute bottom-0 w-px bg-mark", dims.major)}
            style={hang(place(target.at, max))}
          />
        ))}
        {position !== null && (
          <>
            <span
              className={cx("absolute bottom-0 left-0 h-0.5 w-full origin-left transition-transform duration-[400ms] ease-needle", STROKE[tone])}
              style={{ transform: `scaleX(${position / 100})` }}
            />
            <span
              className="pointer-events-none absolute inset-0 transition-transform duration-[400ms] ease-needle"
              style={{ transform: `translateX(${position}%)` }}
            >
              {/* Hangs inside the scale at both ends, so it is never cut in half. */}
              <span
                className={cx("absolute bottom-0 left-0 w-0.5", dims.needle, STROKE[tone])}
                style={{ transform: `translateX(-${position}%)` }}
              />
            </span>
          </>
        )}
      </div>
      {labelled.length > 0 && (
        <div className="relative mt-1 h-4 text-micro text-label" aria-hidden>
          {labelled.map((target) => (
            <span
              key={`${target.at}-${target.label}`}
              className="absolute whitespace-nowrap"
              style={labelPosition(place(target.at, max))}
            >
              {target.label}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/** Keeps a label inside the scale: centred on its tick, or flush with the end it is near. */
function labelPosition(at: number) {
  if (at > 85) return { right: `${100 - at}%` };
  if (at < 15) return { left: `${at}%` };
  return { left: `${at}%`, transform: "translateX(-50%)" };
}

/** Ends on round numbers, with the fewest steps that still give about `steps` intervals. */
export function niceTicks(low: number, high: number, steps = 3): number[] {
  // A flat series still needs some height to sit in.
  const span = high - low || Math.max(Math.abs(high) * 0.1, 1);
  const step = niceStep(span / steps);
  const first = Math.floor(low / step);
  const last = Math.ceil(high / step);
  const end = first === last ? last + 1 : last;
  return Array.from({ length: end - first + 1 }, (_, index) => Number(((first + index) * step).toPrecision(12)));
}

function niceStep(raw: number): number {
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / magnitude;
  const nice = [1, 2, 2.5, 5].find((candidate) => fraction <= candidate + 1e-9) ?? 10;
  return nice * magnitude;
}

interface AxisInput {
  values: readonly (number | null | undefined)[];
  /** Bars are read by length, so their axis has to contain zero. */
  fromZero: boolean;
}

export function axisTicks({ values, fromZero }: AxisInput): number[] {
  const known = values.filter((value): value is number => value !== null && value !== undefined);
  if (known.length === 0) return [0, 1];
  const bounds = fromZero ? [0, ...known] : known;
  return niceTicks(Math.min(...bounds), Math.max(...bounds));
}

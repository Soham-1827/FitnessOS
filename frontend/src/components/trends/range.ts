export const RANGES = [7, 30, 90] as const;

export type Range = (typeof RANGES)[number];

const DEFAULT_RANGE: Range = 30;

export function parseRange(value: string | null): Range {
  return RANGES.find((range) => String(range) === value) ?? DEFAULT_RANGE;
}

export function trendsHref(range: Range, asTable: boolean): string {
  const query = new URLSearchParams({ days: String(range) });
  if (asTable) query.set("view", "table");
  return `/trends?${query}`;
}

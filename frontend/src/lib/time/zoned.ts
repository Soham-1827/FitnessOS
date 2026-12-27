/** Converts between `<input type="datetime-local">` wall-clock text and instants in a named timezone. */

const LOCAL_INPUT = /^\d{4,}-\d{2}-\d{2}T\d{2}:\d{2}$/;

const FIELDS: Intl.DateTimeFormatOptions = {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
};

function wallClock(instant: Date, timeZone: string): Record<string, string> {
  const parts = new Intl.DateTimeFormat("en-GB", { ...FIELDS, timeZone }).formatToParts(instant);
  return Object.fromEntries(parts.map(({ type, value }) => [type, value]));
}

function offsetMs(instant: Date, timeZone: string): number {
  const { year, month, day, hour, minute, second } = wallClock(instant, timeZone);
  const asUtc = Date.UTC(Number(year), Number(month) - 1, Number(day), Number(hour), Number(minute), Number(second));
  return asUtc - Math.floor(instant.getTime() / 1000) * 1000;
}

/** "2026-12-28T06:40" in Asia/Kolkata becomes "2026-12-28T01:10:00.000Z". */
export function toInstant(local: string, timeZone: string): string {
  const guess = new Date(`${local}:00Z`);
  // Date accepts a surprising amount of nonsense, so the shape is checked too.
  if (!LOCAL_INPUT.test(local) || Number.isNaN(guess.getTime())) throw new RangeError(`Not a local date and time: ${local}`);
  const first = new Date(guess.getTime() - offsetMs(guess, timeZone));
  // The offset can differ on the other side of a clock change, so settle it at the resulting instant.
  return new Date(guess.getTime() - offsetMs(first, timeZone)).toISOString();
}

export function toLocalInput(instant: string | Date, timeZone: string): string {
  const { year, month, day, hour, minute } = wallClock(new Date(instant), timeZone);
  return `${year}-${month}-${day}T${hour}:${minute}`;
}

/** Two names can be the same clock (Asia/Calcutta, Asia/Kolkata), so compare what the clocks say. */
export function isSameClock(first: string, second: string, at: Date = new Date()): boolean {
  return first === second || offsetMs(at, first) === offsetMs(at, second);
}

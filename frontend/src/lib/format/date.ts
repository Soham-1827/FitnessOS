const LOCALE = "en-GB";

type Options = Intl.DateTimeFormatOptions;

const cache = new Map<string, Intl.DateTimeFormat>();

function formatter(options: Options): Intl.DateTimeFormat {
  const key = JSON.stringify(options);
  const existing = cache.get(key);
  if (existing) return existing;
  const created = new Intl.DateTimeFormat(LOCALE, options);
  cache.set(key, created);
  return created;
}

const DAY: Options = { weekday: "short", day: "numeric", month: "short" };
const LONG_DAY: Options = { weekday: "long", day: "numeric", month: "long" };
const SHORT_DAY: Options = { day: "numeric", month: "short" };
const TIME: Options = { hour: "2-digit", minute: "2-digit", hourCycle: "h23" };

/** Calendar days ("2026-12-27") have no timezone, so they are read and written as UTC. */
function calendarDay(date: string, options: Options): string {
  return formatter({ ...options, timeZone: "UTC" }).format(new Date(`${date}T00:00:00Z`)).replace(",", "");
}

export const formatDay = (date: string) => calendarDay(date, DAY);
export const formatLongDay = (date: string) => calendarDay(date, LONG_DAY);
export const formatShortDay = (date: string) => calendarDay(date, SHORT_DAY);

/** Instants are always shown in the timezone the API works in, never the browser's. */
export const formatTime = (iso: string, timeZone: string) => formatter({ ...TIME, timeZone }).format(new Date(iso));

export const formatInstantDay = (iso: string, timeZone: string) =>
  formatter({ ...DAY, timeZone }).format(new Date(iso)).replace(",", "");

/** The calendar day an instant falls on, as "2026-12-27". */
export function dayOf(iso: string, timeZone: string): string {
  const parts = formatter({ year: "numeric", month: "2-digit", day: "2-digit", timeZone }).formatToParts(new Date(iso));
  const pick = (type: Intl.DateTimeFormatPartTypes) => parts.find((part) => part.type === type)?.value ?? "";
  return `${pick("year")}-${pick("month")}-${pick("day")}`;
}

export function shiftDay(date: string, days: number): string {
  const shifted = new Date(`${date}T00:00:00Z`);
  shifted.setUTCDate(shifted.getUTCDate() + days);
  return shifted.toISOString().slice(0, 10);
}

/** "Today", "Tomorrow", "Yesterday", otherwise "Sun 27 Dec". */
export function relativeDay(date: string, today: string): string {
  if (date === today) return "Today";
  if (date === shiftDay(today, 1)) return "Tomorrow";
  if (date === shiftDay(today, -1)) return "Yesterday";
  return formatDay(date);
}

/** Event timing from the API's `hours_until`. */
export function formatCountdown(hoursUntil: number): string {
  if (hoursUntil < 0) return "Under way";
  if (hoursUntil < 1) return `in ${Math.max(1, Math.round(hoursUntil * 60))} min`;
  if (hoursUntil < 48) return `in ${Math.round(hoursUntil)} h`;
  return `in ${Math.round(hoursUntil / 24)} days`;
}

export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"] as const;

const LOCALE = "en-GB";

const formatters = new Map<number, Intl.NumberFormat>();

function formatter(digits: number): Intl.NumberFormat {
  const existing = formatters.get(digits);
  if (existing) return existing;
  const created = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: digits });
  formatters.set(digits, created);
  return created;
}

/** "1,250". Trailing zeros are dropped, so 80 kg stays "80" and 82.5 kg stays "82.5". */
export function formatNumber(value: number, digits = 0): string {
  const text = formatter(digits).format(value);
  return text === "-0" ? "0" : text.replace("-", "\u2212");
}

export function formatSigned(value: number, digits = 0): string {
  const text = formatNumber(value, digits);
  return value > 0 && text !== "0" ? `+${text}` : text;
}

/** 7.25 becomes "7h 15m". */
export function formatHours(hours: number): string {
  const minutes = Math.round(Math.abs(hours) * 60);
  const sign = hours < 0 && minutes > 0 ? "\u2212" : "";
  const whole = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (whole === 0) return `${sign}${rest}m`;
  return rest === 0 ? `${sign}${whole}h` : `${sign}${whole}h ${rest}m`;
}

export function formatMinutes(minutes: number): string {
  return minutes < 60 ? `${formatNumber(minutes)} min` : formatHours(minutes / 60);
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${formatNumber(count)} ${count === 1 ? one : many}`;
}

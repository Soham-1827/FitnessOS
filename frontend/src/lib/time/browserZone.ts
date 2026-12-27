/** Browsers still report some zones by names that were replaced years ago. */
const CURRENT_NAME: Record<string, string> = {
  "America/Buenos_Aires": "America/Argentina/Buenos_Aires",
  "America/Godthab": "America/Nuuk",
  "Asia/Calcutta": "Asia/Kolkata",
  "Asia/Katmandu": "Asia/Kathmandu",
  "Asia/Rangoon": "Asia/Yangon",
  "Asia/Saigon": "Asia/Ho_Chi_Minh",
  "Atlantic/Faeroe": "Atlantic/Faroe",
  "Europe/Kiev": "Europe/Kyiv",
};

export const currentZoneName = (zone: string) => CURRENT_NAME[zone] ?? zone;

export const browserZone = () => currentZoneName(Intl.DateTimeFormat().resolvedOptions().timeZone);

/** Every zone the browser knows, plus any that must be selectable even if it does not. */
export function zoneOptions(...always: string[]): string[] {
  return [...new Set([...always, "UTC", ...Intl.supportedValuesOf("timeZone").map(currentZoneName)])].sort();
}

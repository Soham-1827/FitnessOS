export type Theme = "dark" | "light";

/** A cookie, so the server renders the right theme and the page never flashes the wrong one. */
export const THEME_COOKIE = "theme";

const YEAR_SECONDS = 31_536_000;

export function parseTheme(value: string | undefined): Theme {
  return value === "light" ? "light" : "dark";
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  document.cookie = `${THEME_COOKIE}=${theme}; path=/; max-age=${YEAR_SECONDS}; SameSite=Lax`;
}

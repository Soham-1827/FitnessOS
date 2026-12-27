import { expect, type Locator, test as base } from "@playwright/test";

type Options = { expectedErrors: RegExp[]; noConsoleErrors: void };

/** Every test fails on a console error, an uncaught exception or a CSP violation it did not expect. */
export const test = base.extend<Options>({
  expectedErrors: [[], { option: true }],
  noConsoleErrors: [
    async ({ page, expectedErrors }, use) => {
      const errors: string[] = [];
      page.on("console", (message) => {
        if (message.type() === "error") errors.push(message.text());
      });
      page.on("pageerror", (error) => errors.push(String(error)));
      await use();
      expect(errors.filter((text) => !expectedErrors.some((known) => known.test(text)))).toEqual([]);
    },
    { auto: true },
  ],
});

export const VIEWS = [
  { path: "/today", name: "Today" },
  { path: "/gym", name: "Gym" },
  { path: "/trends", name: "Trends" },
  { path: "/events", name: "Events & Goals" },
];

/** What a meter says to a screen reader, as a number. */
export async function reading(meter: Locator): Promise<number> {
  await expect(meter).toHaveAttribute("aria-valuenow", /\d/);
  return Number(await meter.getAttribute("aria-valuenow"));
}

export { expect };

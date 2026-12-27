import { expect, test, VIEWS } from "./fixtures";

test("the Trends range survives a reload", async ({ page }) => {
  await page.goto("/trends");
  const week = page.getByRole("link", { name: "7 days" });
  await week.click();
  await expect(week).toHaveAttribute("aria-current", /page|true/);
  const address = page.url();
  await page.reload();
  expect(page.url()).toBe(address);
  await expect(week).toHaveAttribute("aria-current", /page|true/);
  await expect(page.getByRole("group", { name: "Sleep chart" })).toBeVisible();
});

for (const width of [320, 768, 1024, 1920]) {
  test(`nothing scrolls sideways at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const { path, name } of VIEWS) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
      await expect(page.getByRole("main").getByRole("heading", { level: 2 }).first()).toBeVisible();
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `${name} at ${width} px`).toBeLessThanOrEqual(0);
    }
  });
}

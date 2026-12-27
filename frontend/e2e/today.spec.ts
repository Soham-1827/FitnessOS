import { expect, reading, test } from "./fixtures";

test.beforeEach(({ page }) => page.goto("/today"));

test("shows the adjusted plan next to the original", async ({ page }) => {
  const card = page.getByRole("region", { name: "Recommendation" });
  await expect(card.getByRole("heading", { level: 2 })).toHaveText(/\w/);
  await expect(card.getByText("Planned", { exact: true })).toBeVisible();
  await expect(card.getByText("Instead", { exact: true })).toBeVisible();
  const [planned, instead] = await card.getByRole("definition").allTextContents();
  expect(planned).toMatch(/\w/);
  expect(instead).toMatch(/\w/);
  expect(instead).not.toBe(planned);
});

test("the water button updates the total", async ({ page }) => {
  const total = page.getByRole("meter", { name: "Water" });
  const before = await reading(total);
  await page.getByRole("button", { name: "Add 250 ml" }).click();
  await expect(total).toHaveAttribute("aria-valuenow", String(before + 250));
  await page.reload();
  await expect(total).toHaveAttribute("aria-valuenow", String(before + 250));
});

test("a check-in changes readiness", async ({ page }) => {
  const score = page.getByRole("meter", { name: "Readiness" });
  const before = await reading(score);
  const card = page.getByRole("region", { name: "Check-in" });
  for (const [group, answer] of [["Energy", "1"], ["Soreness", "5"], ["Adherence", "3"]] as const) {
    await card.getByRole("radiogroup", { name: group }).getByRole("radio", { name: answer }).check();
  }
  await card.getByRole("button", { name: "Save check-in" }).click();
  await expect(card.getByRole("button", { name: "Edit check-in" })).toBeVisible();
  await expect.poll(() => reading(score)).toBeLessThan(before);
});

test.describe("quick add", () => {
  // A phrase the parser refuses is answered with a 422, which the browser logs.
  test.use({ expectedErrors: [/status of 422/] });

  test("shows examples after a miss, saves one, and undoes it", async ({ page }) => {
    const total = page.getByRole("meter", { name: "Water" });
    const before = await reading(total);
    await page.keyboard.press("Control+k");
    const dialog = page.getByRole("dialog", { name: "Quick add" });
    await dialog.getByRole("textbox", { name: "What did you do?" }).fill("asdf qwerty");
    await dialog.getByRole("button", { name: "drank 500ml water" }).click();
    await expect(dialog.getByRole("status", { name: "Preview" })).toContainText("500");
    await dialog.getByRole("button", { name: "Save entry" }).click();
    await expect(total).toHaveAttribute("aria-valuenow", String(before + 500));
    await page.getByRole("region", { name: "Notifications" }).getByRole("button", { name: "Undo" }).click();
    await expect(total).toHaveAttribute("aria-valuenow", String(before));
  });
});

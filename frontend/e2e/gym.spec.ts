import type { Page } from "@playwright/test";

import { expect, test } from "./fixtures";

async function logWorkout(page: Page, name: string, weight: string) {
  await page.getByRole("button", { name: "Log workout" }).first().click();
  const dialog = page.getByRole("dialog", { name: "Log workout" });
  await dialog.getByRole("textbox", { name: "Workout name" }).fill(name);
  await dialog.getByRole("combobox", { name: "Type" }).selectOption("Strength");
  await dialog.getByRole("combobox", { name: "Exercise", exact: true }).fill("Zercher squat");
  await dialog.getByRole("spinbutton", { name: "Reps, set 1" }).fill("5");
  await dialog.getByRole("spinbutton", { name: "Weight in kg, set 1" }).fill(weight);
  await dialog.getByRole("button", { name: "Repeat last set" }).click();
  await expect(dialog.getByRole("spinbutton", { name: "Weight in kg, set 2" })).toHaveValue(weight);
  await dialog.getByRole("button", { name: "Save workout" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("article", { name: `${name}, Today` })).toBeVisible();
}

test("a workout is compared with the last time", async ({ page }) => {
  await page.goto("/gym");
  await logWorkout(page, "First try", "60");
  await logWorkout(page, "Second try", "65");
  const progress = page.getByRole("region", { name: "Exercise progress" });
  await progress.getByRole("combobox", { name: "Exercise" }).selectOption({ label: "Zercher squat" });
  const comparison = /Last session\s*Progressed/i;
  await expect(progress).toContainText(comparison);

  await page.getByRole("article", { name: "Second try, Today" }).getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog", { name: "Delete workout?" }).getByRole("button", { name: /^Delete/ }).click();
  await expect(page.getByRole("article", { name: "Second try, Today" })).toHaveCount(0);
  await expect(progress).not.toContainText(comparison); // the first session has nothing before it
});

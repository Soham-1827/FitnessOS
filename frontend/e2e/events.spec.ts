import { expect, test } from "./fixtures";

test("an event can be added, edited and deleted, and Today follows", async ({ page }) => {
  await page.goto("/events");
  // As a datetime-local field wants it, in the browser's timezone
  const noon = await page.evaluate(() => {
    const day = new Date(Date.now() + 24 * 3600 * 1000);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}T12:00`;
  });

  await page.getByRole("button", { name: "Add event" }).first().click();
  const adding = page.getByRole("dialog", { name: "Add event" });
  await adding.getByRole("textbox", { name: "Event name" }).fill("Harbour half marathon");
  await adding.getByRole("combobox", { name: "Kind" }).selectOption("Race");
  await adding.getByLabel("Starts").fill(noon);
  await adding.getByRole("button", { name: "Add event" }).click();
  await expect(adding).toBeHidden();

  // A race outranks the flight in the demo data, so the recommendation itself changes
  const advice = page.getByRole("region", { name: "Recommendation" });
  const soon = page.getByRole("region", { name: "Next 48 hours" });
  await page.getByRole("link", { name: "Today" }).first().click();
  await expect(soon).toContainText("Harbour half marathon");
  await expect(advice).toContainText("Harbour half marathon");

  await page.getByRole("link", { name: "Events & Goals" }).first().click();
  await page.getByRole("button", { name: /Edit.*Harbour half marathon/ }).click();
  const editing = page.getByRole("dialog", { name: "Edit event" });
  await editing.getByRole("textbox", { name: "Event name" }).fill("Harbour 10K");
  await editing.getByRole("button", { name: "Save event" }).click();
  await expect(editing).toBeHidden();
  await page.getByRole("link", { name: "Today" }).first().click();
  await expect(soon).toContainText("Harbour 10K");

  await page.getByRole("link", { name: "Events & Goals" }).first().click();
  await page.getByRole("button", { name: /Delete.*Harbour 10K/ }).click();
  await page.getByRole("dialog", { name: "Delete event?" }).getByRole("button", { name: "Delete event" }).click();
  await expect(page.getByRole("button", { name: /Harbour 10K/ })).toHaveCount(0);
  await page.getByRole("link", { name: "Today" }).first().click();
  await expect(advice.getByRole("heading", { level: 2 })).toBeVisible();
  await expect(soon).not.toContainText("Harbour");
  await expect(advice).not.toContainText("Harbour");
});

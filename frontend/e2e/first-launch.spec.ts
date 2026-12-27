import { expect, reading, test, VIEWS } from "./fixtures";

const NOON = "12:00:00 +0530";

/** A tiny but complete Apple Health export: steps and a resting heart rate for yesterday. */
function healthExport(day: string): Buffer {
  const record = (type: string, unit: string, value: number) =>
    `<Record type="HKQuantityTypeIdentifier${type}" sourceName="Watch" unit="${unit}" ` +
    `startDate="${day} ${NOON}" endDate="${day} ${NOON}" value="${value}"/>`;
  const records = record("StepCount", "count", 7654) + record("RestingHeartRate", "count/min", 51);
  return Buffer.from(`<?xml version="1.0"?><HealthData locale="en_IN">${records}</HealthData>`);
}

test("removing the demo data leaves a usable empty app", async ({ page }) => {
  await page.goto("/today");
  const notice = page.getByRole("region", { name: "Demo data" });
  await notice.getByRole("button", { name: "Remove demo data" }).click();
  await page.getByRole("dialog", { name: "Remove demo data?" }).getByRole("button", { name: "Remove demo data" }).click();
  await expect(notice).toHaveCount(0);

  for (const { path, name } of VIEWS) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expect(page.getByRole("heading", { name: "The API is not answering" })).toHaveCount(0);
    await expect(page.getByRole("main")).not.toContainText(/NaN|undefined|Invalid Date|null/);
  }

  await page.goto("/today");
  await expect(page.getByRole("region", { name: "Recommendation" }).getByRole("heading")).toBeVisible();
  const water = page.getByRole("meter", { name: "Water" });
  const before = await reading(water);
  await page.getByRole("button", { name: "Add 500 ml" }).click();
  await expect(water).toHaveAttribute("aria-valuenow", String(before + 500));
});

test("importing the same export twice adds nothing the second time", async ({ page }) => {
  await page.goto("/events");
  const yesterday = await page.evaluate(() => {
    const day = new Date(Date.now() - 24 * 3600 * 1000);
    return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(day);
  });
  const card = page.getByRole("region", { name: "Apple Health" });
  const file = { name: "export.xml", mimeType: "text/xml", buffer: healthExport(yesterday) };
  await card.getByLabel("Apple Health export").setInputFiles(file);
  const result = card.getByRole("status").first();
  await expect(result).toContainText("2 new, 0 updated, 0 already here");
  await card.getByLabel("Apple Health export").setInputFiles(file);
  await expect(result).toContainText("0 new, 0 updated, 2 already here");
  await page.goto("/today");
  await expect(page.getByRole("region", { name: "Last 7 days" })).toContainText("7,654");
});

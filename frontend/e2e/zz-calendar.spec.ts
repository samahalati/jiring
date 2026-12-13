import { expect, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

async function openCircle(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/[0-9a-f-]{36}/);
  const cal = page.getByRole("region", { name: "تقویم ماه" });
  await expect(cal.getByTestId("day-1")).toBeVisible(); // the month has loaded
  return cal;
}

test.describe("month calendar", () => {
  test.use({ storageState: stateFile("owner") });

  test("shows the whole month, and a tapped day takes notes, expenses and meals", async ({ page }) => {
    const cal = await openCircle(page);
    // 28..31 day buttons for the whole month, Saturday-first header with a Friday weekend
    const days = cal.locator("[data-testid^=day-]");
    expect(await days.count()).toBeGreaterThanOrEqual(29);
    expect(await days.count()).toBeLessThanOrEqual(31);
    await expect(cal.getByText("ج", { exact: true })).toBeVisible();
    await expect(cal.getByRole("button", { name: "ماه بعد" })).toBeVisible();
    await expect(cal.locator("[aria-current=date]")).toHaveCount(1);

    // tap today -> the day sheet; add a note
    await cal.locator("[aria-current=date]").click();
    const sheet = page.getByRole("dialog");
    await expect(sheet).toBeVisible();
    await sheet.getByRole("button", { name: "یادداشت" }).click();
    await sheet.getByLabel("چه چیزی؟").fill("تولد مریم");
    await sheet.getByLabel("توضیح (اختیاری)").fill("کیک بخریم");
    await sheet.getByRole("button", { name: "ثبت یادداشت" }).click();
    await expect(sheet.getByText("تولد مریم")).toBeVisible();
    await expect(sheet.getByText("کیک بخریم")).toBeVisible();
    await page.keyboard.press("Escape");

    // the cell now says so (screen-reader label) and keeps it after a reload
    await page.reload();
    await expect(cal.locator("[aria-current=date]")).toHaveAttribute("aria-label", /1 یادداشت|۱ یادداشت/);

    // an expense added from the day lands on that day, not "today"
    await cal.getByTestId(/day-/).nth(1).click();
    await page.getByRole("dialog").getByRole("button", { name: "هزینه" }).click();
    await page.getByLabel("مبلغ (تومان)").fill(toFa("250000"));
    await page.getByLabel("بابت چی؟").fill("کادوی تولد");
    await page.getByRole("button", { name: /^ثبت/ }).click();
    await expect(cal.getByTestId(/day-/).nth(1)).toHaveAttribute("aria-label", /۱ هزینه/);

    // clean up: the note is removable by its author
    await cal.locator("[aria-current=date]").click();
    await page.getByRole("dialog").getByRole("button", { name: "حذف تولد مریم" }).click();
    await expect(page.getByRole("dialog").getByText("تولد مریم")).toHaveCount(0);
  });

  test("moves between months and back to today", async ({ page }) => {
    const cal = await openCircle(page);
    const title = cal.getByRole("heading");
    const first = await title.innerText();
    await cal.getByRole("button", { name: "ماه بعد" }).click();
    await expect(title).not.toHaveText(first);
    await expect(cal.getByRole("button", { name: "امروز" })).toBeVisible();
    await cal.getByRole("button", { name: "امروز" }).click();
    await expect(title).toHaveText(first);
  });

  test("never overflows the phone screen", async ({ page }) => {
    await openCircle(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  });
});

test.describe("viewers", () => {
  test.use({ storageState: stateFile("viewer") });
  test("can look at a day but not add to it", async ({ page }) => {
    const cal = await openCircle(page);
    await cal.locator("[aria-current=date]").click();
    const sheet = page.getByRole("dialog");
    await expect(sheet).toBeVisible();
    await expect(sheet.getByRole("button", { name: "یادداشت" })).toHaveCount(0);
    await expect(sheet.getByText("ناظرها فقط می‌توانند ببینند")).toBeVisible();
  });
});

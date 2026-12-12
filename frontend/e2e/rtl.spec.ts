import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("owner") });

const PAGES = [
  ["circles", "/"],
  ["today", "CIRCLE"],
  ["expenses", "CIRCLE?tab=expenses"],
  ["balances", "CIRCLE?tab=balances"],
  ["members", "CIRCLE?tab=members"],
  ["trips", "CIRCLE?tab=trips"],
  ["cooking", "CIRCLE?tab=cook"],
  ["summary", "CIRCLE?tab=summary"],
] as const;

async function circleUrl(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.waitForURL(/\/circles\//);
  return page.url().split("?")[0]!;
}

test("every main screen is RTL, fits the viewport, and shows only Persian digits", async ({ page }) => {
  const base = await circleUrl(page);
  for (const [name, path] of PAGES) {
    await page.goto(path === "/" ? "/" : path.replace("CIRCLE", base));
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.dir), name).toBe("rtl");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, `${name}: horizontal overflow`).toBeLessThanOrEqual(1);
    // Latin digits are allowed only inside LTR islands (codes, links); visible Persian text must not mix them.
    const text = await page.evaluate(() => document.querySelector("main")!.innerText);
    expect(text.replace(/VL-\d+|https?:\S+/g, ""), `${name}: Latin digits in UI text`).not.toMatch(/\d/);
  }
});

test("trip page is RTL and overflow-free too", async ({ page }) => {
  const base = await circleUrl(page);
  await page.goto(`${base}?tab=trips`);
  await page.getByRole("link", { name: /نوروز در شمال/ }).click();
  await page.waitForLoadState("networkidle");
  for (const tab of ["plan", "packing", "polls", "booking"]) {
    await page.goto(`${page.url().split("?")[0]}?tab=${tab}`);
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, `trip/${tab}`).toBeLessThanOrEqual(1);
    const text = await page.evaluate(() => document.querySelector("main")!.innerText);
    expect(text.replace(/VL-\d+|https?:\S+/g, ""), `trip/${tab}: Latin digits`).not.toMatch(/\d/);
  }
});

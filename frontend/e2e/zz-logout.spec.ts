import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("viewer") });

test("logout wipes what this device remembers (shared phones)", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: /خانه‌ی مشترک/ }).first()).toBeVisible();
  await page.waitForTimeout(1500); // let the query cache persist
  expect(await page.evaluate(() => localStorage.getItem("jiring-rq:v1"))).not.toBeNull();

  await page.getByRole("button", { name: "خروج" }).click();
  await expect(page).toHaveURL(/\/login/);
  const left = await page.evaluate(() => ({ rq: localStorage.getItem("jiring-rq:v1"), ob: localStorage.getItem("jiring-outbox:v1") }));
  expect(left.rq).toBeNull();
  expect(left.ob === null || left.ob === "[]").toBe(true);
});

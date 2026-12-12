import { expect, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

// Uses the member account (viewers cannot add expenses).
test.use({ storageState: stateFile("member") });

test("logout with unsynced expenses asks first, in place; nothing is lost on the first press", async ({ page, context }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "هزینه‌ها" }).click();
  await expect(page).toHaveURL(/tab=expenses/); // tabs live in the URL; a reload must keep it
  await expect(page.getByRole("button", { name: "افزودن هزینه" })).toBeVisible();
  await context.setOffline(true);
  await page.getByRole("button", { name: "افزودن هزینه" }).click();
  await page.getByLabel("مبلغ (تومان)").fill(toFa("12000"));
  await page.getByLabel("بابت چی؟").fill("صف خروج");
  await page.getByRole("button", { name: /^ثبت/ }).click();
  await expect(page.getByTestId("pending-expense")).toHaveCount(1);

  await page.getByRole("button", { name: "خروج", exact: true }).click();
  await expect(page.getByRole("button", { name: /خروج و حذف .* هزینه‌ی همگام‌نشده/ })).toBeVisible();
  await expect(page).not.toHaveURL(/\/login/);
  await expect(page.getByTestId("pending-expense")).toHaveCount(1); // still there
  await context.setOffline(false); // let it sync so the shared seed stays clean
  await expect(page.getByTestId("pending-expense")).toHaveCount(0, { timeout: 20_000 });
});

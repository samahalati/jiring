import { expect, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

test.use({ storageState: stateFile("admin") });

test("add an expense, see it listed, voiding is an inline confirm", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("button", { name: "افزودن هزینه" }).click();
  await page.getByLabel("مبلغ (تومان)").fill(toFa("250000"));
  await page.getByLabel("بابت چی؟").fill("کافه");
  await page.getByRole("button", { name: /ثبت/ }).click();
  const row = page.getByRole("button", { name: /کافه/ });
  await expect(row).toBeVisible();
  await expect(row).toContainText("۲۵۰٬۰۰۰"); // grouped Persian digits

  await row.click();
  await page.getByRole("button", { name: "باطل کردن" }).click();
  await page.getByRole("button", { name: "بله، باطل شود" }).click();
  await expect(page.getByRole("button", { name: /کافه/ })).toHaveCount(0);
});

test("submitting an empty expense explains what is missing", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("button", { name: "افزودن هزینه" }).click();
  await page.getByRole("button", { name: /ثبت هزینه/ }).click();
  await expect(page.locator("p[role=alert]")).toContainText("مبلغ");
});

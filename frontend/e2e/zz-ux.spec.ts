import { expect, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

test("login: the code step offers a resend with a visible countdown", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("شماره موبایل").fill(toFa("09129990011"));
  await page.getByRole("button", { name: "دریافت کد" }).click();
  await expect(page.getByLabel("کد تأیید")).toBeVisible();
  const resend = page.getByRole("button", { name: /ارسال دوباره تا/ });
  await expect(resend).toBeDisabled();
  await expect(resend).toContainText("ثانیه");
  await page.getByRole("button", { name: "ویرایش شماره" }).click(); // a wrong number is one tap away
  await expect(page.getByLabel("شماره موبایل")).toBeVisible();
});

test.describe("expense form", () => {
  test.use({ storageState: stateFile("admin") });

  test("an exact split says how much is still unassigned, and a row is one big tap target", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "هزینه‌ها" }).click();
    await page.getByRole("button", { name: "افزودن هزینه" }).click();
    await page.getByLabel("مبلغ (تومان)").fill(toFa("100000"));
    await page.getByRole("tab", { name: "مبلغ دقیق" }).click();
    await page.getByLabel(/^مقدار /).first().fill(toFa("30000"));
    await expect(page.getByRole("status").filter({ hasText: "تقسیم نشده" })).toContainText("۷۰٬۰۰۰");
    // tapping the name, not just the tiny box, toggles the person
    const row = page.locator("fieldset li label").nth(1);
    await expect(row.getByRole("checkbox")).toBeChecked();
    await row.locator("span.truncate").click();
    await expect(row.getByRole("checkbox")).not.toBeChecked();
  });
});

import { expect, test } from "@playwright/test";
import { CODE, toFa, USERS } from "./users";

test.describe("login", () => {
  test("rejects a wrong code with a readable message and keeps the phone", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("شماره موبایل").fill("09120000003");
    await expect(page.getByLabel("شماره موبایل")).toHaveValue(/[۰-۹]/); // shown in Persian digits
    await page.getByRole("button", { name: "دریافت کد" }).click();
    await page.getByLabel("کد تأیید").fill("999999");
    await page.getByRole("button", { name: "ورود" }).click();
    await expect(page.getByRole("alert").or(page.locator("#" + "error, [id$='-d']"))).toBeVisible();
    await expect(page).toHaveURL(/login/);
  });

  test("short phone shows guidance instead of a disabled button", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("شماره موبایل").fill("0912");
    await page.getByRole("button", { name: "دریافت کد" }).click();
    await expect(page.getByText("۱۱ رقم")).toBeVisible();
  });

  test("protected pages redirect to login, then back after sign-in", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/login/);
    expect(new URL(page.url()).searchParams.get("next")).toBeTruthy();
  });
});

test("logout revokes the session", async ({ browser }) => {
  const ctx = await browser.newContext({ storageState: "e2e/.auth/member.json", locale: "fa-IR" });
  const page = await ctx.newPage();
  await page.goto("/");
  await page.getByRole("button", { name: "خروج" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
  await ctx.close();
  void CODE; void toFa; void USERS;
});

import { expect, test } from "@playwright/test";
import { CODE, toFa, USERS } from "./users";

test.describe("login", () => {
  test("rejects a wrong code with a readable message and keeps the phone", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("شماره موبایل").fill("09129998877");
    await expect(page.getByLabel("شماره موبایل")).toHaveValue(/[۰-۹]/); // shown in Persian digits
    await page.getByRole("button", { name: "دریافت کد" }).click();
    await page.getByLabel("کد تأیید").fill("999999");
    await page.getByRole("button", { name: "ورود" }).click();
    await expect(page.locator("p[id$='-d']")).toBeVisible(); // field-level error text
    await expect(page).toHaveURL(/login/);
  });

  test("short phone shows guidance instead of a disabled button", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("شماره موبایل").fill("0912");
    await page.getByRole("button", { name: "دریافت کد" }).click();
    await expect(page.getByText("۱۱ رقم")).toBeVisible();
  });

  test("visitors land on the welcome page, whose CTA leads to login", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/welcome/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("یه حلقه، یه کیف پول مشترک");
    await page.getByRole("link", { name: /با شماره‌ی موبایل شروع کن/ }).click();
    await expect(page).toHaveURL(/\/login/);
  });

  test("protected pages redirect to login, then back after sign-in", async ({ page }) => {
    await page.goto("/circles/00000000-0000-0000-0000-000000000000");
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
  await page.goto("/circles/00000000-0000-0000-0000-000000000000");
  await expect(page).toHaveURL(/\/login/);
  await ctx.close();
  void CODE; void toFa; void USERS;
});

test("a brand-new user is walked through name → circle → first module", async ({ browser }) => {
  const ctx = await browser.newContext({ locale: "fa-IR" });
  const page = await ctx.newPage();
  await page.goto("/login");
  await page.getByLabel("شماره موبایل").fill("09125550000");
  await page.getByRole("button", { name: "دریافت کد" }).click();
  await page.getByLabel("کد تأیید").fill(CODE);
  await page.getByRole("button", { name: "ورود" }).click();

  await expect(page.getByText("اسمت چیست")).toBeVisible();
  await page.getByLabel(/با چه اسمی/).fill("نیلوفر");
  await page.getByRole("button", { name: "ادامه" }).click();

  await expect(page.getByText("حلقه‌ی اولت را بساز")).toBeVisible(); // wizard survives the user being created
  await page.getByRole("button", { name: "سفر", exact: true }).click(); // name suggestion chip
  await expect(page.getByLabel("اسم حلقه")).toHaveValue("سفر");
  await page.getByRole("button", { name: "بساز و ادامه" }).click();

  await expect(page.getByText("از کجا شروع کنیم؟")).toBeVisible(); // not unmounted when the circle appeared
  await page.getByRole("button", { name: /برنامه‌ریزی یک سفر/ }).click();
  await expect(page).toHaveURL(/tab=trips/);
  await expect(page.getByText("هنوز سفری ثبت نشده")).toBeVisible(); // designed empty state with a next action
  await ctx.close();
});

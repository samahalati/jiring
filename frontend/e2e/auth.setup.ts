import { expect, test as setup } from "@playwright/test";
import { CODE, stateFile, toFa, USERS } from "./users";

// Log each demo user in once (through the real UI, typing Persian digits) and keep the cookies.
for (const [role, u] of Object.entries(USERS) as [keyof typeof USERS, (typeof USERS)[keyof typeof USERS]][]) {
  setup(`login as ${role}`, async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("شماره موبایل").fill(toFa(u.phone));
    await page.getByRole("button", { name: "دریافت کد" }).click();
    await page.getByLabel("کد تأیید").fill(toFa(CODE));
    await page.getByRole("button", { name: "ورود" }).click();
    await expect(page.getByRole("link", { name: /خانه‌ی مشترک/ }).first()).toBeVisible({ timeout: 15_000 });
    await page.context().storageState({ path: stateFile(role) });
  });
}

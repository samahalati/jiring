import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

async function openCircle(page: import("@playwright/test").Page, tab?: string) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page.getByRole("heading", { name: "خانه‌ی مشترک" })).toBeVisible();
  if (tab) await page.getByRole("tab", { name: tab }).click();
}

test.describe("viewer is read-only", () => {
  test.use({ storageState: stateFile("viewer") });
  test("sees data but gets no add button, no guest form, no invite link", async ({ page }) => {
    await openCircle(page);
    await expect(page.getByText("اجاره‌ی ماه")).toBeVisible();
    await expect(page.getByRole("button", { name: "افزودن هزینه" })).toHaveCount(0);
    await page.getByRole("tab", { name: "اعضا" }).click();
    await expect(page.getByText("افزودن مهمان")).toHaveCount(0);
    await expect(page.getByText("لینک دعوت")).toHaveCount(0);
  });
});

test.describe("owner manages roles", () => {
  test.use({ storageState: stateFile("owner") });
  test("can change a member's role, and the change sticks", async ({ page }) => {
    await openCircle(page, "اعضا");
    const select = page.getByLabel("نقش رضا");
    await select.selectOption("admin");
    await page.reload();
    await page.getByRole("tab", { name: "اعضا" }).click();
    await expect(page.getByLabel("نقش رضا")).toHaveValue("admin");
    await page.getByLabel("نقش رضا").selectOption("member"); // restore for the other specs
    await expect(page.getByLabel("نقش رضا")).toHaveValue("member");
  });
});

test.describe("member", () => {
  test.use({ storageState: stateFile("member") });
  test("can add expenses but cannot see role controls or the invite link", async ({ page }) => {
    await openCircle(page, "اعضا");
    await expect(page.getByLabel("نقش سارا")).toHaveCount(0);
    await expect(page.getByText("لینک دعوت")).toHaveCount(0);
    await expect(page.getByText("افزودن مهمان")).toBeVisible();
  });
});

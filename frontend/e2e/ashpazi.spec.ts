import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

const toEn = (s: string) => s.replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)));

async function openCook(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "آشپزی" }).click();
}

test.describe("owner cooks by today's prices", () => {
  test.use({ storageState: stateFile("owner") });

  test("recipes are cheapest first and the budget filter narrows them", async ({ page }) => {
    await openCook(page);
    const titles = page.getByRole("list").first().getByRole("listitem");
    const perServing = async () =>
      (await titles.allInnerTexts()).map((t) => Number(toEn(t.match(/⁦([۰-۹٬]+)⁩/)![1]!).replace(/٬/g, "")));
    let sorted: number[] = [];
    await expect(async () => {
      sorted = await perServing();
      expect(sorted.length).toBeGreaterThan(3); // wait until the whole list has rendered
    }).toPass();
    expect(sorted).toEqual([...sorted].sort((a, b) => a - b)); // cheapest first
    const all = sorted.length;
    await page.getByRole("button", { name: /تا نفری ۵۰٬۰۰۰/ }).click();
    await expect(async () => expect(await titles.count()).toBeLessThan(all)).toPass();
    await expect(page.getByText("قورمه‌سبزی")).toHaveCount(0);
  });

  test("scaling servings rescales cost; prices show a trend", async ({ page }) => {
    await openCook(page);
    await page.getByRole("button", { name: /^کوکو سبزی/ }).click();
    const dialog = page.getByRole("dialog");
    const before = await dialog.getByText("جمع هزینه").locator("xpath=following-sibling::p").innerText();
    await dialog.getByRole("button", { name: "بیشتر" }).click();
    await dialog.getByRole("button", { name: "بیشتر" }).click();
    await expect(dialog.getByText("جمع هزینه").locator("xpath=following-sibling::p")).not.toHaveText(before);
    expect(await dialog.innerText()).not.toMatch(/[0-9]/);
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "قیمت‌ها" }).click();
    await expect(page.getByText(/نسبت به ماه قبل/).first()).toBeVisible();
  });

  test("plan a meal, then buy the groceries once -> ledger expense", async ({ page }) => {
    await openCook(page);
    await page.getByRole("button", { name: "برنامه و خرید" }).click();
    await expect(page.getByRole("region", { name: "لیست خرید" })).toContainText("برنج");
    await page.getByRole("button", { name: /افزودن ناهار/ }).first().click();
    await page.getByLabel("غذا").selectOption((await page.locator("option", { hasText: "عدس‌پلو" }).getAttribute("value"))!);
    await page.getByRole("button", { name: "ثبت در برنامه" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByText(/عدس‌پلو/).first()).toBeVisible();

    const list = page.getByRole("region", { name: "لیست خرید" });
    await list.getByRole("button", { name: /خرید انجام شد/ }).click();
    await expect(list.getByText("در دفتر خرج‌ها ثبت شد")).toBeVisible();
    await expect(list.getByRole("button", { name: /خرید انجام شد/ })).toHaveCount(0);

    await page.getByRole("tab", { name: "هزینه‌ها" }).click();
    await expect(page.getByText("خرید مواد غذایی")).toBeVisible();
  });
});

test.describe("viewer can read but not change the menu", () => {
  test.use({ storageState: stateFile("viewer") });
  test("no add/plan/buy controls", async ({ page }) => {
    await openCook(page);
    await expect(page.getByRole("button", { name: "دستور جدید" })).toHaveCount(0);
    await page.getByRole("button", { name: "برنامه و خرید" }).click();
    await expect(page.getByRole("button", { name: /افزودن ناهار/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /خرید انجام شد/ })).toHaveCount(0);
  });
});

import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

const toEn = (s: string) => s.replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)));

async function openCook(page: import("@playwright/test").Page, view = "غذاها") {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "آشپزی" }).click();
  await page.getByRole("group", { name: "بخش آشپزی" }).getByRole("button", { name: view, exact: true }).click();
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

test.describe("pantry: share what you have, see what you can cook", () => {
  test.use({ storageState: stateFile("owner") });

  test("matches follow the pantry: ready, almost, expiring first; circle view adds others' items", async ({ page }) => {
    await openCook(page, "آشپزخانه");
    // seeded owner pantry: 6 eggs (expire in 2 days), tomatoes, a little rice; Reza shares oil, salt, onion
    await expect(page.getByRole("region", { name: "موجودی" })).toContainText("تخم‌مرغ");
    await expect(page.getByRole("region", { name: "موجودی" }).getByText("روز مانده").first()).toBeVisible();
    const matches = page.getByRole("region", { name: "چی می‌شود پخت" });
    await expect(matches.getByRole("listitem")).toHaveCount(0); // alone: oil/salt are Reza's, nothing is complete
    await matches.getByRole("button", { name: /کم‌وکسری/ }).click();
    await expect(matches.getByRole("listitem").first()).toContainText("املت گوجه");
    await expect(matches.getByRole("listitem").first()).toContainText("کم داری");

    await page.getByRole("button", { name: "همه‌ی اعضا" }).click();
    const together = page.getByRole("region", { name: "چی می‌شود پخت" });
    await together.getByRole("button", { name: /الان می‌پزم/ }).click();
    await expect(together.getByRole("listitem").first()).toContainText("املت گوجه");
    await expect(together.getByRole("listitem").first()).toContainText("آماده‌ی پخت");
    await expect(together.getByRole("listitem").first()).toContainText("تخم‌مرغ زودتر از بقیه");
    await expect(page.getByRole("region", { name: "موجودی" })).toContainText("رضا");
  });

  test("tap an ingredient in, set the amount, it appears and counts", async ({ page }) => {
    await openCook(page, "آشپزخانه");
    // Buying groceries (an earlier test) stocks the pantry, so start from a pantry without it.
    const row = page.getByRole("region", { name: "موجودی" }).getByRole("listitem").filter({ hasText: "سبزی کوکو" });
    if (await row.count()) {
      await row.getByRole("button", { name: "حذف", exact: true }).click();
      await row.getByRole("button", { name: "حذف شود؟" }).click();
    }
    await expect(page.getByRole("region", { name: "موجودی" })).not.toContainText("سبزی کوکو");
    await page.getByRole("searchbox", { name: "جستجوی ماده برای افزودن" }).fill("سبزی کوکو");
    await page.getByRole("region", { name: "افزودن ماده" }).getByRole("button", { name: /سبزی کوکو/ }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("button", { name: /۱ کیلو/ }).click();
    expect(await dialog.innerText()).not.toMatch(/[0-9]/);
    await dialog.getByRole("button", { name: "اضافه به آشپزخانه" }).click();
    await expect(page.getByRole("region", { name: "موجودی" })).toContainText("سبزی کوکو");
    await page.getByRole("group", { name: "فیلتر نتیجه" }).getByRole("button", { name: /کم‌وکسری/ }).click();
    await expect(page.getByRole("region", { name: "چی می‌شود پخت" })).toContainText("کوکو سبزی");
  });
});

test.describe("viewer can read but not change the menu", () => {
  test.use({ storageState: stateFile("viewer") });
  test("no add/plan/buy controls", async ({ page }) => {
    await openCook(page);
    await expect(page.getByRole("button", { name: "دستور جدید" })).toHaveCount(0);
    await page.getByRole("group", { name: "بخش آشپزی" }).getByRole("button", { name: "آشپزخانه", exact: true }).click();
    await expect(page.getByRole("region", { name: "افزودن ماده" })).toHaveCount(0);
    await page.getByRole("button", { name: "برنامه و خرید" }).click();
    await expect(page.getByRole("button", { name: /افزودن ناهار/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /خرید انجام شد/ })).toHaveCount(0);
  });
});

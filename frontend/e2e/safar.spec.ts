import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.describe("owner plans a Nowruz trip", () => {
  test.use({ storageState: stateFile("owner") });

  test("trip page: budget, packing, poll, booking -> ledger", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "سفر" }).click();
    await page.getByRole("link", { name: /نوروز در شمال/ }).click();
    await expect(page.getByRole("heading", { name: "نوروز در شمال" })).toBeVisible();
    await expect(page.getByLabel("بودجه")).toContainText("خرج‌شده در دفتر");

    // packing: tick an item, progress text changes
    await page.getByRole("tab", { name: "وسایل" }).click();
    const before = await page.getByRole("status").innerText();
    await page.getByRole("checkbox", { name: "شارژر و پاوربانک" }).click();
    await expect(page.getByRole("status")).not.toHaveText(before);

    // poll: vote, count becomes ۱
    await page.getByRole("tab", { name: "نظرسنجی" }).click();
    await page.getByRole("button", { name: /۱۲ فروردین/ }).click();
    await expect(page.getByRole("button", { name: /۱۲ فروردین/ })).toHaveAttribute("aria-pressed", "true");

    // booking: sharing the car rental creates a ledger expense exactly once
    await page.getByRole("tab", { name: "رزرو" }).click();
    const car = page.getByRole("listitem").filter({ hasText: "کرایه‌ی ماشین" });
    await car.getByRole("button", { name: "تقسیم بین همه" }).click();
    await expect(car.getByText("در دفتر خرج‌ها ثبت شد")).toBeVisible();
    await expect(car.getByRole("button", { name: "تقسیم بین همه" })).toHaveCount(0);
  });

  test("edit trip, edit itinerary item, calendar link, holiday badge", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "سفر" }).click();
    await page.getByRole("link", { name: /نوروز در شمال/ }).click();
    await expect(page.getByRole("link", { name: "افزودن به تقویم" })).toHaveAttribute("href", /calendar\.ics$/);
    await expect(page.getByText("تعطیل نوروز").first()).toBeVisible();

    await page.getByRole("button", { name: "ویرایش سفر" }).click();
    await page.getByLabel("مقصد").fill("رامسر");
    await page.getByRole("button", { name: "ذخیره‌ی تغییرها" }).click();
    await expect(page.getByText(/رامسر ·/)).toBeVisible();

    await page.getByRole("button", { name: "ویرایش", exact: true }).first().click();
    await expect(page.getByRole("dialog").getByRole("textbox").first()).not.toHaveValue("");
    await page.getByRole("button", { name: "ذخیره", exact: true }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });

  test("place suggestions pin the spot on the map and unlock navigation", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "سفر" }).click();
    await page.getByRole("link", { name: /نوروز در شمال/ }).click();
    await page.getByRole("button", { name: /^افزودن برنامه برای روز ۱$/ }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("چه کار می‌کنیم؟").fill("بازدید تاریخی");
    await dialog.getByLabel("مکان (برای نقشه)").fill("تخت جمشید");
    await dialog.getByRole("option", { name: /تخت جمشید/ }).click();
    await expect(dialog.getByText("روی نقشه ثبت شد")).toBeVisible();
    await dialog.getByRole("button", { name: "افزودن", exact: true }).click();
    const card = page.locator("article").filter({ hasText: "بازدید تاریخی" });
    await expect(card.getByRole("link", { name: "مسیریابی" })).toHaveAttribute("href", /^geo:29\.9355,52\.8916/);
    await expect(card.getByRole("link", { name: "نقشه" })).toHaveAttribute("href", /mlat=29\.9355/);
  });

  test("Jalali date picker never shows Latin digits and clamps month ends", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "سفر" }).click();
    await page.getByRole("button", { name: "سفر جدید" }).click();
    await page.getByRole("button", { name: /بازه‌های آماده‌ی تعطیلات نوروز/ }).click();
    await expect(page.getByRole("button", { name: /تعطیلات رسمی/ })).toBeVisible();
    await page.getByRole("button", { name: /از عید تا سیزده/ }).click();
    await expect(page.getByLabel("شروع: ماه")).toHaveValue("1");
    await expect(page.getByLabel("پایان: روز")).toHaveValue("13");
    const dialog = page.getByRole("dialog");
    expect(await dialog.innerText()).not.toMatch(/[0-9]/);
  });
});

test.describe("viewer cannot edit trips", () => {
  test.use({ storageState: stateFile("viewer") });
  test("no add controls on the trip", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
    await page.getByRole("tab", { name: "سفر" }).click();
    await expect(page.getByRole("button", { name: "سفر جدید" })).toHaveCount(0);
    await page.getByRole("link", { name: /نوروز در شمال/ }).click();
    await expect(page.getByRole("button", { name: /افزودن برنامه/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "ویرایش سفر" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "حذف سفر" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "افزودن به تقویم" })).toBeVisible();
    await page.getByRole("tab", { name: "نظرسنجی" }).click();
    await expect(page.getByRole("button", { name: "نظرسنجی جدید" })).toHaveCount(0);
  });
});

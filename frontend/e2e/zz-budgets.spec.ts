import { expect, type Page, test } from "@playwright/test";
import { stateFile } from "./users";

const api = (page: Page, method: string, path: string, body?: unknown) =>
  page.evaluate(async ([m, p, b]) => {
    const r = await fetch(p as string, { method: m as string, headers: { "content-type": "application/json", "idempotency-key": crypto.randomUUID() }, body: b ? JSON.stringify(b) : undefined });
    return { status: r.status, json: r.status === 204 ? null : await r.json() };
  }, [method, path, body] as const);

async function openCircle(page: Page) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/([0-9a-f-]{36})/);
  return /circles\/([0-9a-f-]{36})/.exec(page.url())![1]!;
}

test.describe("admin sets a budget", () => {
  test.use({ storageState: stateFile("owner") });

  test("a category budget shows progress, warns on Today and is removable", async ({ page }) => {
    const circle = await openCircle(page);
    const url = `/api/v1/circles/${circle}/budgets/`;
    // The demo data already has spending this month, so derive a limit that puts "fun" at 90 %.
    await api(page, "DELETE", `${url}fun/`);
    expect((await api(page, "PUT", url, { category: "fun", limit: 10 ** 12 })).status).toBe(200);
    const members = (await api(page, "GET", `/api/v1/circles/${circle}/members/`)).json as { id: string; is_me: boolean }[];
    const me = members.find((m) => m.is_me)!.id;
    const add = 9_000_000;
    expect((await api(page, "POST", `/api/v1/circles/${circle}/expenses/`, { description: "بولینگ بودجه", amount: add, category: "fun", paid_by: [{ member: me, amount: add }], split_kind: "equal", split: { members: [me] } })).status).toBe(201);
    const spent = ((await api(page, "GET", url)).json as { rows: { category: string; spent: number }[] }).rows.find((r) => r.category === "fun")!.spent;
    await api(page, "DELETE", `${url}fun/`);
    const limitToman = Math.ceil(spent / 0.9 / 10);

    await page.getByRole("tab", { name: "آمار" }).click();
    await expect(page).toHaveURL(/tab=summary/);
    const card = page.getByRole("region", { name: "بودجه‌ی ماه" });
    await card.getByRole("button", { name: /بودجه$/ }).click();
    await card.getByRole("button", { name: /تفریح/ }).click();
    await card.getByLabel("سقف ماهانه (تومان)").fill(String(limitToman));
    expect(await card.innerText()).not.toMatch(/[0-9]/);
    await card.getByRole("button", { name: "ثبت بودجه" }).click();

    const row = card.getByTestId("budget-fun");
    await expect(row).toContainText("رو به پایان");
    await expect(row).toContainText("۹۰٪");
    await expect(row.getByRole("meter")).toHaveAttribute("aria-valuenow", "90");

    await page.getByRole("tab", { name: "امروز" }).click();
    await expect(page.getByTestId("today-budget-fun")).toContainText("رو به پایان است");

    // the next expense crosses 100 %: the row flips to "over" and the bell has the alert
    expect((await api(page, "POST", `/api/v1/circles/${circle}/expenses/`, { description: "بولینگ دوباره", amount: add, category: "fun", paid_by: [{ member: me, amount: add }], split_kind: "equal", split: { members: [me] } })).status).toBe(201);
    // written behind the app's back, so drop the (still fresh) persisted cache before opening it again
    await page.evaluate(() => localStorage.removeItem("jiring-rq:v1"));
    await page.goto(`/circles/${circle}`);
    await expect(page.getByTestId("today-budget-fun")).toContainText("تمام شد");

    await page.getByRole("tab", { name: "آمار" }).click();
    await row.getByRole("button", { name: "حذف سقف" }).click();
    await row.getByRole("button", { name: "حذف شود؟" }).click();
    await expect(page.getByTestId("budget-fun")).toHaveCount(0);
  });
});

test.describe("members cannot manage budgets", () => {
  test.use({ storageState: stateFile("member") });

  test("no add button, the card is read-only or absent", async ({ page }) => {
    await openCircle(page);
    await page.getByRole("tab", { name: "آمار" }).click();
    await expect(page).toHaveURL(/tab=summary/);
    await expect(page.getByRole("button", { name: /بودجه$/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "حذف سقف" })).toHaveCount(0);
  });
});

import { expect, type Page, request as pwRequest, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

// Admin works on the phone; owner is "someone else" changing the same expense from another device.
test.use({ storageState: stateFile("admin") });

const api = (page: Page, method: string, path: string, body?: unknown) =>
  page.evaluate(async ([m, p, b]) => {
    const r = await fetch(p as string, { method: m as string, headers: { "content-type": "application/json", "idempotency-key": crypto.randomUUID() }, body: b ? JSON.stringify(b) : undefined });
    return { status: r.status, json: r.status === 204 ? null : await r.json() };
  }, [method, path, body] as const);

async function seed(page: Page, description: string) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/([0-9a-f-]{36})/);
  const circle = /circles\/([0-9a-f-]{36})/.exec(page.url())![1]!;
  const members = (await api(page, "GET", `/api/v1/circles/${circle}/members/`)).json as { id: string; is_me: boolean }[];
  const me = members.find((m) => m.is_me)!.id;
  const made = await api(page, "POST", `/api/v1/circles/${circle}/expenses/`, {
    description, amount: 1_000_000, category: "food", paid_by: [{ member: me, amount: 1_000_000 }], split_kind: "equal", split: { members: members.map((m) => m.id) },
  });
  expect(made.status).toBe(201);
  await page.getByRole("tab", { name: "هزینه‌ها" }).click();
  await expect(page).toHaveURL(/tab=expenses/);
  return { circle, id: (made.json as { id: string }).id };
}

/** The same expense edited by the owner from a second device, straight through the BFF. */
async function otherDeviceEdits(circle: string, id: string, body: object) {
  const ctx = await pwRequest.newContext({ baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", storageState: stateFile("owner") });
  const r = await ctx.patch(`/api/v1/circles/${circle}/expenses/${id}/`, { data: body, headers: { "idempotency-key": crypto.randomUUID() } });
  expect(r.status()).toBe(200);
  await ctx.dispose();
}

const row = (page: Page, text: string) => page.getByRole("button", { name: new RegExp(text) });

test("edit offline: shows as queued on the row, then syncs once", async ({ page, context }) => {
  const { id, circle } = await seed(page, "شام قابل‌ویرایش");
  await page.reload();
  await expect(row(page, "شام قابل‌ویرایش")).toBeVisible();
  await context.setOffline(true);
  await row(page, "شام قابل‌ویرایش").click();
  await page.getByRole("button", { name: "ویرایش", exact: true }).click();
  await page.getByLabel("بابت چی؟").fill("شام ویرایش‌شده");
  await page.getByRole("button", { name: "ذخیره‌ی تغییرات" }).click();
  await expect(page.getByTestId("row-waiting")).toContainText("ویرایش در صف");
  await context.setOffline(false);
  await expect(page.getByTestId("row-waiting")).toHaveCount(0, { timeout: 20_000 });
  await expect(row(page, "شام ویرایش‌شده")).toHaveCount(1);
  await expect(row(page, "شام قابل‌ویرایش")).toHaveCount(0);
  await api(page, "DELETE", `/api/v1/circles/${circle}/expenses/${(await currentId(page, circle, "شام ویرایش‌شده"))}/`);
  void id;
});

async function currentId(page: Page, circle: string, description: string) {
  const list = (await api(page, "GET", `/api/v1/circles/${circle}/expenses/?limit=50`)).json as { results?: { id: string; description: string }[]; expenses?: { id: string; description: string }[] };
  return (list.results ?? list.expenses ?? []).find((e) => e.description === description)!.id;
}

test("conflict: someone edited it first, my queued edit waits for my decision, then applies on top", async ({ page, context }) => {
  const { id, circle } = await seed(page, "اجاره‌ی مهمانی");
  await page.reload();
  await expect(row(page, "اجاره‌ی مهمانی")).toBeVisible();
  await context.setOffline(true);
  await row(page, "اجاره‌ی مهمانی").click();
  await page.getByRole("button", { name: "ویرایش", exact: true }).click();
  await page.getByLabel("بابت چی؟").fill("اجاره‌ی مهمانی (نسخه‌ی من)");
  await page.getByRole("button", { name: "ذخیره‌ی تغییرات" }).click();
  await expect(page.getByTestId("row-waiting")).toBeVisible();

  await otherDeviceEdits(circle, id, { description: "اجاره‌ی مهمانی (نسخه‌ی علی)" }); // meanwhile, elsewhere
  await context.setOffline(false);

  const conflict = page.getByTestId("conflict-item");
  await expect(conflict).toBeVisible({ timeout: 20_000 });
  await expect(conflict).toContainText("تغییر کرده");
  await expect(row(page, "نسخه‌ی علی")).toBeVisible(); // their edit is what the ledger shows, nothing was overwritten
  await conflict.getByRole("button", { name: /روی نسخه‌ی جدید اعمال شود/ }).click();
  await expect(conflict).toHaveCount(0, { timeout: 20_000 });
  await expect(row(page, "نسخه‌ی من")).toHaveCount(1);
  await expect(row(page, "نسخه‌ی علی")).toHaveCount(0);
});

test("conflict: deleting something that was edited meanwhile never silently deletes the new version", async ({ page, context }) => {
  const { id, circle } = await seed(page, "بنزین سفر");
  await page.reload();
  await expect(row(page, "بنزین سفر")).toBeVisible();
  await context.setOffline(true);
  await row(page, "بنزین سفر").click();
  await page.getByRole("button", { name: "باطل کردن" }).click();
  await page.getByRole("button", { name: "بله، باطل شود" }).click();
  await expect(page.getByTestId("row-waiting")).toContainText("حذف در صف");

  await otherDeviceEdits(circle, id, { description: "بنزین سفر (اصلاح‌شده)" });
  await context.setOffline(false);

  const conflict = page.getByTestId("conflict-item");
  await expect(conflict).toBeVisible({ timeout: 20_000 });
  await expect(row(page, "اصلاح‌شده")).toBeVisible(); // still there
  await conflict.getByRole("button", { name: /تغییر|لازم نیست/ }).first().click(); // keep it: leave the new version alone
  await page.getByRole("button", { name: "بله، کنار گذاشته شود" }).click();
  await expect(conflict).toHaveCount(0);
  await expect(row(page, "اصلاح‌شده")).toHaveCount(1);
  void toFa;
});

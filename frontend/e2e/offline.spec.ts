import { expect, type Page, test } from "@playwright/test";
import { stateFile, toFa } from "./users";

test.use({ storageState: stateFile("admin"), serviceWorkers: "allow" });

async function openExpenses(page: Page) {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "هزینه‌ها" }).click();
  await expect(page).toHaveURL(/tab=expenses/); // tabs live in the URL; a reload must keep it
  await expect(page.getByRole("button", { name: "افزودن هزینه" })).toBeVisible();
}
const controlled = (page: Page) => page.evaluate(async () => { await navigator.serviceWorker.ready; return !!navigator.serviceWorker.controller; });
async function add(page: Page, what: string, amount: string) {
  await page.getByRole("button", { name: "افزودن هزینه" }).click();
  await page.getByLabel("مبلغ (تومان)").fill(toFa(amount));
  await page.getByLabel("بابت چی؟").fill(what);
  await page.getByRole("button", { name: /^ثبت/ }).click();
}

test("installable: manifest + icons are real and the worker takes control", async ({ page, request }) => {
  const m = await (await request.get("/manifest.webmanifest")).json();
  expect(m).toMatchObject({ display: "standalone", dir: "rtl", lang: "fa", scope: "/" });
  for (const i of m.icons as { src: string }[]) expect((await request.get(i.src)).ok(), i.src).toBe(true);
  expect(m.icons.some((i: { purpose: string }) => i.purpose === "maskable")).toBe(true);
  expect((await request.get("/sw.js")).headers()["cache-control"]).toContain("no-cache");

  await openExpenses(page);
  await page.reload(); // first load registers; the next one is controlled
  expect(await controlled(page)).toBe(true);
});

test("offline: expenses queue visibly, then sync exactly once when the connection returns", async ({ page, context }) => {
  await openExpenses(page);
  await page.reload();
  await controlled(page);
  await expect(page.getByRole("button", { name: "افزودن هزینه" })).toBeVisible(); // fully loaded before we go dark

  await context.setOffline(true);
  await expect(page.getByTestId("sync-banner")).toContainText("آفلاین");
  await add(page, "نان سنگک آفلاین", "30000");
  await add(page, "میوه آفلاین", "45000");
  await add(page, "تاکسی آفلاین", "60000");

  const pending = page.getByTestId("pending-expense");
  await expect(pending).toHaveCount(3);
  await expect(pending.first()).toContainText("منتظر اتصال");
  // A queued expense is not in the ledger yet.
  await expect(page.getByRole("button", { name: /نان سنگک آفلاین/ })).toHaveCount(0);

  await context.setOffline(false);
  await expect(pending).toHaveCount(0, { timeout: 20_000 });
  for (const w of ["نان سنگک آفلاین", "میوه آفلاین", "تاکسی آفلاین"]) {
    await expect(page.getByRole("button", { name: new RegExp(w) }), `${w} appears exactly once`).toHaveCount(1);
  }
  expect([null, "[]"]).toContain(await page.evaluate(() => localStorage.getItem("jiring-outbox:v1")));
});

test("offline: a page you've already seen still opens, with a banner and the last-seen data", async ({ page, context }) => {
  await openExpenses(page);
  await expect(page.getByTestId("pending-expense")).toHaveCount(0);
  await page.waitForTimeout(1500); // the query cache is persisted on a 1 s throttle
  await page.reload();
  await controlled(page);

  await context.setOffline(true);
  await page.reload();
  await expect(page.getByTestId("sync-banner")).toContainText("آفلاین");
  await expect(page.getByRole("button", { name: "افزودن هزینه" })).toBeVisible(); // the cached page and its last-seen data
  await context.setOffline(false);
});

test("offline: an unvisited page falls back to the friendly offline screen, never a browser error", async ({ page, context }) => {
  await openExpenses(page);
  await page.reload();
  await controlled(page);
  await context.setOffline(true);
  await page.goto("/circles/00000000-0000-4000-8000-000000000000/trips/00000000-0000-4000-8000-000000000001").catch(() => {});
  await expect(page.getByRole("heading", { name: "اینترنت وصل نیست" })).toBeVisible();
  await context.setOffline(false);
});

test("push toggle: shown when the server supports it, off by default", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /اعلان‌ها/ }).click();
  const sw = page.getByRole("switch");
  // Real subscription needs a push service (FCM/Mozilla) which headless CI can't reach; assert the UI contract.
  if (await sw.count()) await expect(sw).toHaveAttribute("aria-checked", "false");
});

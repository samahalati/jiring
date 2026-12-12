import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("owner") });

// The query cache is persisted for offline use. Rendering from it before hydration finished made
// the client tree differ from the server HTML (React #418) on every visit after the first.
test("reloading with a warm persisted cache hydrates without errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\//);
  await expect(page.getByRole("tab", { name: "امروز" })).toBeVisible();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("jiring-rq:v1")?.includes("members") ?? false)).toBe(true);
  for (let i = 0; i < 2; i++) {
    await page.reload();
    await expect(page.getByRole("tab", { name: "امروز" })).toBeVisible();
    await page.waitForLoadState("networkidle");
  }
  expect(errors).toEqual([]);
});

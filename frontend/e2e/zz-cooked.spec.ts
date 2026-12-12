import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("owner") });

test("'we cooked it' takes the ingredients out of the pantry, once", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/([0-9a-f-]{36})/);
  const circle = /circles\/([0-9a-f-]{36})/.exec(page.url())![1];

  const call = (method: string, url: string, body?: unknown) =>
    page.evaluate(async ([m, u, b]) => {
      const r = await fetch(u as string, { method: m as string, headers: { "content-type": "application/json" }, body: b ? JSON.stringify(b) : undefined });
      return { status: r.status, json: r.status === 204 ? null : await r.json() };
    }, [method, url, body] as const);
  const stock = async (ingredient: string) =>
    ((await call("GET", `/api/v1/circles/${circle}/pantry/?scope=circle`)).json as { ingredient: string; qty: number }[])
      .filter((i) => i.ingredient === ingredient)
      .reduce((s, i) => s + i.qty, 0);

  const ingredient = ((await call("GET", "/api/v1/ashpazi/ingredients/")).json as { id: string }[])[2]!.id;
  const recipe = await call("POST", `/api/v1/circles/${circle}/recipes/`, { title: "غذای آزمایشی پخت", base_servings: 1, minutes: 5, steps: "", lines: [{ ingredient, qty: 10 }] });
  expect(recipe.status).toBe(201);
  expect((await call("PUT", `/api/v1/circles/${circle}/pantry/`, { ingredient, qty: 25, shared: true })).status).toBe(200);
  const day = (await call("GET", `/api/v1/circles/${circle}/today/`)).json.date as string;
  expect((await call("PUT", `/api/v1/circles/${circle}/meal-plan/`, { day, meal: "lunch", recipe: recipe.json.id, servings: 1 })).status).toBe(200);
  const before = await stock(ingredient);

  await page.getByRole("tab", { name: "آشپزی" }).click();
  await page.getByRole("group", { name: "بخش آشپزی" }).getByRole("button", { name: "برنامه و خرید", exact: true }).click();
  await page.getByRole("button", { name: /پختیم غذای آزمایشی پخت/ }).click();

  const result = page.getByTestId("cooked-result");
  await expect(result).toContainText("غذای آزمایشی پخت پخته شد");
  await expect(result).toContainText("از انبار کم شد");
  await expect(page.getByText("پخته شد", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /پختیم غذای آزمایشی پخت/ })).toHaveCount(0);
  expect(await stock(ingredient)).toBe(before - 10);

  // a second tap (another device) is refused and does not deduct again
  const entry = ((await call("GET", `/api/v1/circles/${circle}/meal-plan/?start=${day}&end=${day}`)).json as { id: string; meal: string }[]).find((e) => e.meal === "lunch")!;
  const again = await call("POST", `/api/v1/circles/${circle}/meal-plan/${entry.id}/cooked/`);
  expect(again.status).toBe(409);
  expect(again.json.error.code).toBe("already_cooked");
  expect(await stock(ingredient)).toBe(before - 10);
});

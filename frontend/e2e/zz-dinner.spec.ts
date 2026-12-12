import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("owner") });

test("one tap plans tonight's dinner from what the circle has", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/([0-9a-f-]{36})/);
  const circle = /circles\/([0-9a-f-]{36})/.exec(page.url())![1];

  // Self-contained: earlier specs change the pantry, so make sure one recipe is fully cookable.
  const send = (method: string, url: string, body?: unknown) =>
    page.evaluate(async ([m, u, b]) => {
      const r = await fetch(u as string, { method: m as string, headers: { "content-type": "application/json" }, body: b ? JSON.stringify(b) : undefined });
      return { status: r.status, json: r.status === 204 ? null : await r.json() };
    }, [method, url, body] as const);
  const ingredient = ((await send("GET", "/api/v1/ashpazi/ingredients/")).json as { id: string }[])[0]!.id;
  const recipe = await send("POST", `/api/v1/circles/${circle}/recipes/`, { title: "املت یک‌دقیقه‌ای", base_servings: 4, minutes: 10, steps: "", lines: [{ ingredient, qty: 1 }] });
  expect(recipe.status).toBe(201);
  expect((await send("PUT", `/api/v1/circles/${circle}/pantry/`, { ingredient, qty: 100_000, shared: true })).status).toBe(200);

  // Clear tonight's seeded dinner through the API so there is something to suggest.
  const day = await page.evaluate(async (id) => (await (await fetch(`/api/v1/circles/${id}/today/`)).json()).date as string, circle);
  const plan = await page.evaluate(async ([id, d]) => (await (await fetch(`/api/v1/circles/${id}/meal-plan/?start=${d}&end=${d}`)).json()) as { id: string; meal: string }[], [circle, day]);
  for (const e of plan.filter((x) => x.meal === "dinner")) {
    await page.evaluate(async ([id, entry]) => void (await fetch(`/api/v1/circles/${id}/meal-plan/${entry}/`, { method: "DELETE" })), [circle, e.id]);
  }

  // A lunch is already planned: it must not hide the dinner suggestion.
  await send("PUT", `/api/v1/circles/${circle}/meal-plan/`, { day, meal: "lunch", recipe: (recipe.json as { id: string }).id, servings: 4 });

  await page.reload();
  await expect(page.getByText("ناهار:")).toBeVisible();
  const box = page.getByTestId("dinner-suggestion");
  await expect(box).toBeVisible();
  await expect(box).toContainText("پیشنهاد امشب");
  await box.getByRole("button", { name: /همین را می‌پزیم/ }).click();
  await expect(box).toHaveCount(0);
  await expect(page.getByText("شام:")).toBeVisible();
});

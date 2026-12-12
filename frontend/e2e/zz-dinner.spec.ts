import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

test.use({ storageState: stateFile("owner") });

test("one tap plans tonight's dinner from what the circle has", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await expect(page).toHaveURL(/\/circles\/([0-9a-f-]{36})/);
  const circle = /circles\/([0-9a-f-]{36})/.exec(page.url())![1];

  // Clear tonight's seeded dinner through the API so there is something to suggest.
  const day = await page.evaluate(async (id) => (await (await fetch(`/api/v1/circles/${id}/today/`)).json()).date as string, circle);
  const plan = await page.evaluate(async ([id, d]) => (await (await fetch(`/api/v1/circles/${id}/meal-plan/?start=${d}&end=${d}`)).json()) as { id: string; meal: string }[], [circle, day]);
  for (const e of plan.filter((x) => x.meal === "dinner")) {
    await page.evaluate(async ([id, entry]) => void (await fetch(`/api/v1/circles/${id}/meal-plan/${entry}/`, { method: "DELETE" })), [circle, e.id]);
  }

  await page.reload();
  const box = page.getByTestId("dinner-suggestion");
  await expect(box).toBeVisible();
  await expect(box).toContainText("پیشنهاد امشب");
  await box.getByRole("button", { name: /همین را می‌پزیم/ }).click();
  await expect(box).toHaveCount(0);
  await expect(page.getByText("شام:")).toBeVisible();
});

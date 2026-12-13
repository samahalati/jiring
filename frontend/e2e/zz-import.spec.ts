import { expect, test } from "@playwright/test";
import { stateFile } from "./users";

// The e2e backend has no crawl hosts, so the web is faked at the API: this checks the screens
// (search -> pick a link -> reviewable draft -> save), the crawler itself is covered by pytest.
const SEARCH = "11111111-1111-4111-8111-111111111111";
const READ = "22222222-2222-4222-8222-222222222222";
const job = (over: object) => ({ id: SEARCH, status: "pending", query: "", url: "", candidates: [], draft: null, error: "", ...over });
const DRAFT = {
  title: "املت گوجه تست", base_servings: 2, minutes: 15, steps: "گوجه را نرم کن.", source_url: "https://recipes.example.ir/r/1",
  lines: [], unmatched: [{ text: "زعفران به مقدار لازم", reason: "no_ingredient" }],
};

test.use({ storageState: stateFile("owner") });

test("a recipe found on the web arrives as a draft to review", async ({ page }) => {
  let polls = 0;
  await page.route("**/recipe-imports/", (r) =>
    r.request().method() === "GET"
      ? r.fulfill({ json: { enabled: true, can_search: true } })
      : r.fulfill({ status: 202, json: JSON.parse(r.request().postData()!).url ? job({ id: READ, url: DRAFT.source_url }) : job({ query: "املت" }) }),
  );
  await page.route(`**/recipe-imports/${SEARCH}/`, (r) => {
    polls += 1; // the first poll still says "pending", then the links arrive
    const candidates = [{ title: "دستور املت گوجه", url: DRAFT.source_url }];
    r.fulfill({ json: polls < 2 ? job({}) : job({ status: "ready", candidates }) });
  });
  await page.route(`**/recipe-imports/${READ}/`, (r) =>
    r.fulfill({ json: job({ id: READ, status: "ready", url: DRAFT.source_url, draft: DRAFT }) }),
  );
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "آشپزی" }).click();
  await page.getByRole("group", { name: "بخش آشپزی" }).getByRole("button", { name: "غذاها", exact: true }).click();
  await page.getByRole("button", { name: "خواندن دستور از وب" }).click();
  await page.getByLabel("اسم غذا یا لینک دستور").fill("املت");
  await page.getByRole("button", { name: "جستجو" }).click();
  await page.getByRole("button", { name: /دستور املت گوجه/ }).click();
  const form = page.getByRole("dialog");
  await expect(form.getByLabel("اسم غذا", { exact: true })).toHaveValue("املت گوجه تست");
  await expect(form.getByText("recipes.example.ir")).toBeVisible();
  await form.getByText(/ماده اضافه نشد/).click();
  await expect(form.getByText(/ماده‌اش در فهرست نیست/)).toBeVisible();
});

test("the web button stays hidden when the server has import switched off", async ({ page }) => {
  await page.route("**/recipe-imports/", (r) => r.fulfill({ json: { enabled: false, can_search: false } }));
  await page.goto("/");
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click();
  await page.getByRole("tab", { name: "آشپزی" }).click();
  await page.getByRole("group", { name: "بخش آشپزی" }).getByRole("button", { name: "غذاها", exact: true }).click();
  await expect(page.getByRole("button", { name: "دستور جدید" })).toBeVisible();
  await expect(page.getByRole("button", { name: "خواندن دستور از وب" })).toHaveCount(0);
});

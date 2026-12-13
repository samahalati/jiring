// Records docs/demo/tour.webm against the seeded e2e stack (scripts/e2e-stack.sh start).
//   cd frontend && node scripts/record-tour.cjs   (set PW_CHROMIUM to a chrome binary if needed)
const { chromium, devices } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "../..");
const toFa = (s) => s.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[+d]);
const pause = (p, ms = 1100) => p.waitForTimeout(ms);

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.PW_CHROMIUM });
  const dir = fs.mkdtempSync("/tmp/tour-");
  const ctx = await browser.newContext({
    ...devices["Pixel 7"], deviceScaleFactor: 1, viewport: { width: 412, height: 860 },
    locale: "fa-IR", timezoneId: "Asia/Tehran",
    storageState: path.join(root, "frontend/e2e/.auth/owner.json"),
    recordVideo: { dir, size: { width: 412, height: 860 } },
  });
  const page = await ctx.newPage();
  const tab = async (name) => { await page.getByRole("tab", { name, exact: true }).first().click(); await pause(page); };

  await page.goto("http://localhost:3000/"); await pause(page);
  await page.getByRole("link", { name: /خانه‌ی مشترک/ }).first().click(); await pause(page, 1800);
  await page.getByRole("region", { name: "تقویم ماه" }).scrollIntoViewIfNeeded(); await pause(page, 1200);
  await page.locator("[aria-current=date]").click(); await pause(page, 1600);
  await page.keyboard.press("Escape"); await pause(page, 600);
  await tab("هزینه‌ها");
  await page.getByRole("button", { name: "افزودن هزینه" }).click(); await pause(page, 700);
  await page.getByLabel("مبلغ (تومان)").pressSequentially(toFa("640000"), { delay: 90 });
  await page.getByLabel("بابت چی؟").pressSequentially("شام رستوران", { delay: 70 }); await pause(page, 800);
  await page.getByRole("button", { name: /^ثبت/ }).click(); await pause(page, 1600);
  await tab("تسویه"); await pause(page, 1200);
  await tab("اعضا");
  await tab("سفر");
  await page.getByRole("link", { name: /نوروز در شمال/ }).click(); await pause(page, 1500);
  for (const t of ["وسایل", "نظرسنجی", "رزرو"]) await tab(t);
  await ctx.close(); await browser.close();
  const [vid] = fs.readdirSync(dir).filter((f) => f.endsWith(".webm"));
  fs.copyFileSync(path.join(dir, vid), path.join(root, "docs/demo/tour.webm"));
  console.log("saved docs/demo/tour.webm", fs.statSync(path.join(root, "docs/demo/tour.webm")).size >> 10, "KB");
})();

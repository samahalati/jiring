import { defineConfig, devices } from "@playwright/test";

const base = process.env.E2E_BASE_URL ?? "http://localhost:3000";
// Locally the sandbox ships Chromium at a fixed path; in CI `playwright install chromium` is used.
const executablePath = process.env.PW_CHROMIUM || undefined;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false, // one seeded database, tests mutate it in a known order
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  outputDir: "test-results",
  use: { baseURL: base, locale: "fa-IR", timezoneId: "Asia/Tehran", trace: "retain-on-failure", screenshot: "only-on-failure", launchOptions: { executablePath } },
  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    { name: "mobile", use: { ...devices["Pixel 7"], launchOptions: { executablePath } }, dependencies: ["setup"], testIgnore: /auth\.setup\.ts/ },
    { name: "desktop", use: { viewport: { width: 1280, height: 800 } }, dependencies: ["setup"], testIgnore: /auth\.setup\.ts/, testMatch: /(rbac|safar)\.spec\.ts/ },
  ],
});

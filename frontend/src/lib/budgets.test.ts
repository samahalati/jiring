import { describe, expect, it } from "vitest";
import { budgetLine, periodLabel } from "./budgets";

describe("budgets", () => {
  it("labels the Jalali period", () => {
    expect(periodLabel("1405-01")).toBe("فروردین ۱۴۰۵");
    expect(periodLabel("1403-12")).toBe("اسفند ۱۴۰۳");
  });
  it("shows percent while within the limit and the overrun after", () => {
    const warn = budgetLine({ state: "warn", percent: 85, spent: 8_500_000, limit: 10_000_000 });
    expect(warn).toContain("۸۵٪");
    expect(warn).not.toMatch(/[0-9]/);
    expect(budgetLine({ state: "over", percent: 120, spent: 12_000_000, limit: 10_000_000 })).toMatch(/^از سقف گذشته/);
  });
});

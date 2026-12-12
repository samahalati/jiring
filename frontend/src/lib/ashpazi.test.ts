import { describe, expect, it } from "vitest";
import { fmtQty, trend } from "./ashpazi";

describe("ashpazi helpers", () => {
  it("formats quantities in Persian with sensible units", () => {
    expect(fmtQty(400, "g")).toBe("۴۰۰ گرم");
    expect(fmtQty(1500, "g")).toBe("۱٫۵ کیلو");
    expect(fmtQty(2000, "g")).toBe("۲ کیلو");
    expect(fmtQty(250, "ml")).toBe("۲۵۰ میلی‌لیتر");
    expect(fmtQty(6, "piece")).toBe("۶ عدد");
  });
  it("computes the month trend only when there is history", () => {
    expect(trend(110, 100)).toBe(10);
    expect(trend(90, 100)).toBe(-10);
    expect(trend(100, null)).toBeNull();
    expect(trend(null, 100)).toBeNull();
  });
});

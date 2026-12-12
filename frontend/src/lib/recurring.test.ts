import { describe, expect, it } from "vitest";
import { clampEvery, describeRhythm } from "./recurring";

describe("describeRhythm", () => {
  it("speaks in Persian digits and names the calendar for months", () => {
    expect(describeRhythm("month", 1, "jalali", 5)).toBe("هر ماه (روز ۵ ماه شمسی)");
    expect(describeRhythm("month", 3, "gregorian", 31)).toBe("هر ۳ ماه (روز ۳۱ ماه میلادی)");
    expect(describeRhythm("day", 10, "jalali", 1)).toBe("هر ۱۰ روز");
    expect(describeRhythm("week", 2, "jalali", 1)).toBe("هر دو هفته");
  });
  it("clamps garbage the same way the server validates", () => {
    expect(clampEvery(0, "day")).toBe(1);
    expect(clampEvery(999, "day")).toBe(365);
    expect(clampEvery(99, "week")).toBe(52);
    expect(clampEvery(Number.NaN, "month")).toBe(1);
  });
});

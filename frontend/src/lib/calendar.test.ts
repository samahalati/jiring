import { describe, expect, it } from "vitest";
import type { CalendarDay } from "./api/hooks";
import { dayLabel, isEmpty, marksOf, shiftMonth, spendLine } from "./calendar";

const day = (over: Partial<CalendarDay> = {}): CalendarDay => ({
  date: "2026-11-25", day: 4, weekday: "چهارشنبه", is_friday: false, is_holiday: false, occasions: [],
  expenses: null, notes: [], meals: [], trips: [], recurring: [], ...over,
});

describe("shiftMonth", () => {
  it("wraps across year ends in both directions", () => {
    expect(shiftMonth(1405, 12, 1)).toEqual([1406, 1]);
    expect(shiftMonth(1405, 1, -1)).toEqual([1404, 12]);
    expect(shiftMonth(1405, 9, 0)).toEqual([1405, 9]);
    expect(shiftMonth(1405, 11, 14)).toEqual([1407, 1]);
  });
});

describe("marksOf", () => {
  it("is empty for a quiet day and lists each kind once", () => {
    expect(marksOf(day())).toEqual([]);
    expect(isEmpty(day())).toBe(true);
    const busy = day({ expenses: { count: 2, total: 5_000_000 }, notes: [{ id: "n", title: "x", note: "", mine: true }], recurring: [{ id: "r", description: "اجاره", amount: 1 }] });
    expect(marksOf(busy)).toEqual(["spend", "note", "recurring"]);
  });
  it("a trip alone is not a dot but still makes the day non-empty", () => {
    const t = day({ trips: [{ id: "t", title: "شمال" }] });
    expect(marksOf(t)).toEqual([]);
    expect(isEmpty(t)).toBe(false);
  });
});

describe("dayLabel / spendLine", () => {
  it("reads out the date and everything on it in Persian digits", () => {
    const d = day({ is_holiday: true, occasions: ["نوروز"], expenses: { count: 3, total: 1_500_000 }, trips: [{ id: "t", title: "شمال" }] });
    expect(dayLabel(d, "آذر")).toBe("۴ آذر، تعطیل، نوروز، ۳ هزینه، سفر: شمال");
    expect(spendLine(d)).toContain("۳ هزینه");
    expect(spendLine(day())).toBe("");
  });
});

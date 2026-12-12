import { describe, expect, it } from "vitest";
import { daysBetween, daysUntil, eachDay, fromParts, inclusiveDays, monthLength, nowruzIso, toParts } from "./jdate";

describe("jdate", () => {
  it("knows Nowruz for recent years", () => {
    expect(nowruzIso(1403)).toBe("2024-03-20");
    expect(nowruzIso(1404)).toBe("2025-03-21");
    expect(nowruzIso(1405)).toBe("2026-03-21");
  });
  it("round-trips Jalali <-> ISO", () => {
    expect(toParts("2026-03-21")).toEqual({ y: 1405, m: 1, d: 1 });
    expect(fromParts({ y: 1405, m: 1, d: 13 })).toBe("2026-04-02");
  });
  it("clamps a day past the end of the month", () => {
    expect(monthLength(1405, 7)).toBe(30); // Mehr
    expect(fromParts({ y: 1405, m: 7, d: 31 })).toBe(fromParts({ y: 1405, m: 7, d: 30 }));
  });
  it("handles leap-year Esfand", () => {
    expect(monthLength(1403, 12)).toBe(30);
    expect(monthLength(1404, 12)).toBe(29);
  });
  it("counts days without timezone surprises", () => {
    expect(daysBetween("2026-03-21", "2026-04-02")).toBe(12);
    expect(inclusiveDays("2026-03-21", "2026-04-02")).toBe(13);
    expect(eachDay("2026-03-30", "2026-04-02")).toEqual(["2026-03-30", "2026-03-31", "2026-04-01", "2026-04-02"]);
    expect(daysUntil("2026-03-21", "2026-03-01")).toBe(20);
  });
});

import { afterEach, vi } from "vitest";
import { todayIso } from "./jdate";

describe("todayIso", () => {
  afterEach(() => vi.useRealTimers());
  it("uses the local calendar day, not UTC", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 2, 21, 0, 30)); // 00:30 local on 21 March
    expect(todayIso()).toBe("2026-03-21");
  });
});

import { addDays } from "./jdate";
describe("addDays", () => {
  it("crosses month and year ends", () => {
    expect(addDays("2026-03-30", 3)).toBe("2026-04-02");
    expect(addDays("2025-12-30", 3)).toBe("2026-01-02");
  });
});

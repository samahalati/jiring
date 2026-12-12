import { faNum } from "./money";

const UNIT: Record<string, string> = { day: "روز", week: "هفته", month: "ماه" };
const CAL: Record<string, string> = { jalali: "شمسی", gregorian: "میلادی" };

/** "هر ماه (روز ۵ ماهِ شمسی)", "هر ۱۰ روز", "هر دو هفته": what the user's rhythm means in words. */
export function describeRhythm(unit: string, every: number, calendar: string, anchor: number): string {
  const u = UNIT[unit] ?? unit;
  const base = every === 1 ? `هر ${u}` : every === 2 && unit === "week" ? "هر دو هفته" : `هر ${faNum(every)} ${u}`;
  return unit === "month" ? `${base} (روز ${faNum(anchor)} ماه ${CAL[calendar] ?? ""})` : base;
}

export const clampEvery = (n: number, unit: string): number => Math.max(1, Math.min(n || 1, { day: 365, week: 52, month: 24 }[unit] ?? 1));

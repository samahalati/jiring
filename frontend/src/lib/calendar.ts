import type { CalendarDay } from "./api/hooks";
import { faNum, formatToman } from "./money";

/** Saturday-first, as the Persian week runs. Friday (last) is the weekend. */
export const WEEKDAYS = ["ش", "ی", "د", "س", "چ", "پ", "ج"] as const;
export const WEEKDAY_NAMES = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"] as const;

export type Mark = "spend" | "note" | "meal" | "recurring";
/** What each dot on a day means; the legend and the cells share this one table. */
export const MARKS: { id: Mark; label: string; dot: string }[] = [
  { id: "spend", label: "هزینه", dot: "bg-brand" },
  { id: "note", label: "یادداشت", dot: "bg-amber-500" },
  { id: "meal", label: "غذا", dot: "bg-mint" },
  { id: "recurring", label: "قسط و تکرارشونده", dot: "bg-ink" },
];

export function marksOf(d: CalendarDay): Mark[] {
  const out: Mark[] = [];
  if (d.expenses) out.push("spend");
  if (d.notes.length) out.push("note");
  if (d.meals.length) out.push("meal");
  if (d.recurring.length) out.push("recurring");
  return out;
}

export const isEmpty = (d: CalendarDay) => marksOf(d).length === 0 && !d.trips.length;

/** Shift a Jalali (year, month) by whole months, wrapping at year ends. */
export function shiftMonth(year: number, month: number, delta: number): [number, number] {
  const n = year * 12 + (month - 1) + delta;
  return [Math.floor(n / 12), (n % 12) + 1];
}

/** The screen-reader name of a day cell: the date, then everything on it. */
export function dayLabel(d: CalendarDay, monthName: string): string {
  const parts = [`${faNum(d.day)} ${monthName}`];
  if (d.is_holiday) parts.push("تعطیل");
  parts.push(...d.occasions);
  if (d.expenses) parts.push(`${faNum(d.expenses.count)} هزینه`);
  if (d.notes.length) parts.push(`${faNum(d.notes.length)} یادداشت`);
  if (d.meals.length) parts.push(`${faNum(d.meals.length)} غذا`);
  if (d.recurring.length) parts.push(`${faNum(d.recurring.length)} قسط`);
  if (d.trips.length) parts.push(`سفر: ${d.trips.map((t) => t.title).join("، ")}`);
  return parts.join("، ");
}

export const spendLine = (d: CalendarDay) => (d.expenses ? `${faNum(d.expenses.count)} هزینه · جمع ${formatToman(d.expenses.total)}` : "");

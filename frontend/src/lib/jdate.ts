import { jalaaliMonthLength, toGregorian, toJalaali } from "jalaali-js";

export const MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"];
export interface JParts { y: number; m: number; d: number }

const pad = (n: number) => String(n).padStart(2, "0");
const utc = (iso: string) => { const [y, m, d] = iso.split("-").map(Number); return Date.UTC(y!, m! - 1, d!); };

export const toParts = (iso: string): JParts => { const [y, m, d] = iso.split("-").map(Number); const j = toJalaali(y!, m!, d!); return { y: j.jy, m: j.jm, d: j.jd }; };
export const monthLength = (y: number, m: number) => jalaaliMonthLength(y, m);

/** Jalali y/m/d -> ISO date. A day past the month's end (31 Shahrivar -> 31 Mehr) is clamped. */
export function fromParts({ y, m, d }: JParts): string {
  const g = toGregorian(y, m, Math.min(d, monthLength(y, m)));
  return `${g.gy}-${pad(g.gm)}-${pad(g.gd)}`;
}

export const jalaliYear = (iso: string) => toParts(iso).y;
export const nowruzIso = (year: number) => fromParts({ y: year, m: 1, d: 1 });
export const daysBetween = (a: string, b: string) => Math.round((utc(b) - utc(a)) / 864e5);
export const inclusiveDays = (a: string, b: string) => daysBetween(a, b) + 1;

export function eachDay(start: string, end: string): string[] {
  return Array.from({ length: Math.max(0, inclusiveDays(start, end)) }, (_, i) => new Date(utc(start) + i * 864e5).toISOString().slice(0, 10));
}

/** Whole days from `today` until `iso` (negative: already started). */
export const daysUntil = (iso: string, today = new Date().toISOString().slice(0, 10)) => daysBetween(today, iso);

/** Jalali year of the Nowruz that is ongoing (first 13 days) or next. */
export const upcomingNowruzYear = (today = new Date().toISOString().slice(0, 10)) => {
  const y = jalaliYear(today);
  return daysBetween(nowruzIso(y), today) <= 12 ? y : y + 1;
};

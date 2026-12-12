/** Display helpers for recipe quantities and prices. Quantities are whole base units (g / ml / piece). */
import { faNum } from "./money";

export type Unit = "g" | "ml" | "piece";

export function fmtQty(qty: number, unit: Unit): string {
  if (unit === "piece") return `${faNum(qty)} عدد`;
  const big = qty >= 1000;
  const n = big ? Math.round((qty / 1000) * 10) / 10 : qty; // 1500 g -> 1.5 kg
  const text = big && !Number.isInteger(n) ? n.toString().replace(".", "٫").replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[+d]!) : faNum(n);
  return `${text} ${unit === "g" ? (big ? "کیلو" : "گرم") : big ? "لیتر" : "میلی‌لیتر"}`;
}

export const packLabel = (unit: Unit): string => (unit === "g" ? "هر کیلو" : unit === "ml" ? "هر لیتر" : "هر عدد");

/** Percent change vs a month ago, or null when there is no history to compare. */
export const trend = (now: number | null, before: number | null): number | null =>
  now == null || before == null || before === 0 ? null : Math.round(((now - before) / before) * 100);

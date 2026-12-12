import { faNum, formatToman } from "./money";

/** WMO weather code (Open-Meteo) → short Persian label. */
export function weatherLabel(code: number | null | undefined): string {
  if (code == null) return "";
  if (code === 0) return "آسمان صاف";
  if (code <= 3) return "نیمه‌ابری";
  if (code === 45 || code === 48) return "مه‌آلود";
  if (code >= 51 && code <= 57) return "نم‌نم باران";
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return "بارانی";
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "برفی";
  if (code >= 95) return "رعد و برق";
  return "ابری";
}

/** US AQI bands → label and a tone for the badge. */
export function aqiBand(aqi: number): { label: string; tone: "good" | "warn" | "bad" } {
  if (aqi <= 50) return { label: "هوای پاک", tone: "good" };
  if (aqi <= 100) return { label: "هوای قابل قبول", tone: "good" };
  if (aqi <= 150) return { label: "ناسالم برای گروه‌های حساس", tone: "warn" };
  if (aqi <= 200) return { label: "ناسالم", tone: "bad" };
  return { label: "بسیار ناسالم", tone: "bad" };
}

/** One honest sentence about the user's position in the circle (Rials; + is owed to me). */
export function balanceLine(rials: number): string {
  if (rials === 0) return "حساب‌هایت صاف است";
  return rials > 0 ? `${formatToman(rials)} طلبکاری` : `${formatToman(-rials)} بدهکاری`;
}

export const dayWord = (n: number): string => (n === 0 ? "امروز" : n === 1 ? "فردا" : `${faNum(n)} روز دیگر`);
export const MEAL_LABEL: Record<string, string> = { lunch: "ناهار", dinner: "شام" };

export const PRAYER_LABEL = [["fajr", "اذان صبح"], ["sunrise", "طلوع آفتاب"], ["dhuhr", "اذان ظهر"], ["sunset", "غروب آفتاب"], ["maghrib", "اذان مغرب"], ["midnight", "نیمه‌شب شرعی"]] as const;
export type PrayerKey = (typeof PRAYER_LABEL)[number][0];

const toMinutes = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));

/** The first time of the day that has not passed yet (`nowMinutes` = minutes since local midnight).
 * Midnight sits after 23:00 so it is naturally last; after it there is no "next" today. */
export function nextPrayer(times: Record<PrayerKey, string>, nowMinutes: number): PrayerKey | null {
  const next = PRAYER_LABEL.find(([k]) => toMinutes(times[k]) > nowMinutes);
  return next ? next[0] : null;
}

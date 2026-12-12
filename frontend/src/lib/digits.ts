/** One place for digit handling: the UI shows Persian digits everywhere; the API always gets ASCII. */
const FA = "۰۱۲۳۴۵۶۷۸۹";
const AR = "٠١٢٣٤٥٦٧٨٩";

export const toAscii = (s: string): string =>
  [...s].map((c) => (FA.includes(c) ? String(FA.indexOf(c)) : AR.includes(c) ? String(AR.indexOf(c)) : c)).join("");

export const toFa = (s: string): string => s.replace(/\d/g, (d) => FA[Number(d)] as string);

/** Keep only digits (any script), capped to `max`. Returns ASCII. */
export const onlyDigits = (s: string, max = 32): string => toAscii(s).replace(/\D/g, "").slice(0, max);

/** "09123456789" → "۰۹۱۲ ۳۴۵ ۶۷۸۹" (display only). */
export const formatPhone = (digits: string): string =>
  toFa([digits.slice(0, 4), digits.slice(4, 7), digits.slice(7, 11)].filter(Boolean).join(" "));

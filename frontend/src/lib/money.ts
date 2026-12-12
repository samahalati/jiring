/** Money is an integer number of Rials end to end; Toman (÷10) is display only. */
const PERSIAN = "۰۱۲۳۴۵۶۷۸۹";
const ARABIC = "٠١٢٣٤٥٦٧٨٩";

export const toRial = (toman: number): number => Math.round(toman) * 10;
export const toToman = (rials: number): number => Math.round(rials / 10);

/** 1234567 → "۱٬۲۳۴٬۵۶۷". Done by hand so it renders identically on every browser and in tests. */
export const faNum = (n: number): string =>
  Math.trunc(n)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, "٬")
    .replace(/\d/g, (d) => PERSIAN[Number(d)] as string);

/** Wrapped in RTL isolates so the sign and unit never jump around inside mixed-direction text. */
export function formatToman(rials: number, opts: { sign?: boolean } = {}): string {
  const sign = rials < 0 ? "−" : opts.sign && rials > 0 ? "+" : "";
  return `\u2067\u2066${sign}${faNum(Math.round(Math.abs(rials) / 10))}\u2069 تومان\u2069`;
}

/** "۱۲٬۵۰۰" / "12,500" / "12500" → 12500 (returns 0 for junk). */
export function parseToman(input: string): number {
  const ascii = [...input]
    .map((c) => (PERSIAN.indexOf(c) >= 0 ? PERSIAN.indexOf(c) : ARABIC.indexOf(c) >= 0 ? ARABIC.indexOf(c) : c))
    .join("")
    .replace(/[^\d]/g, "");
  return ascii ? Number(ascii) : 0;
}

/** Group digits while typing, keeping Persian numerals. */
export const groupDigits = (toman: number): string => (toman ? faNum(toman) : "");

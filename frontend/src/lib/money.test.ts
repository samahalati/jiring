import { describe, expect, it } from "vitest";
import { formatToman, parseToman, toRial } from "./money";

describe("money", () => {
  it("parses Persian, Arabic and Latin digits with separators", () => {
    expect(parseToman("۱۲٬۵۰۰")).toBe(12500);
    expect(parseToman("١٢,٥٠٠")).toBe(12500);
    expect(parseToman("abc")).toBe(0);
  });
  it("converts toman to rial exactly", () => expect(toRial(125_000)).toBe(1_250_000));
  it("formats rials as Persian toman", () => {
    expect(formatToman(1_250_000)).toBe("\u2067\u2066۱۲۵٬۰۰۰\u2069 تومان\u2069");
    expect(formatToman(-50)).toBe("\u2067\u2066−۵\u2069 تومان\u2069");
  });
});

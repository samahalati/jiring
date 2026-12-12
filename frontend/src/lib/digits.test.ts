import { describe, expect, it } from "vitest";
import { formatPhone, onlyDigits, toAscii, toFa } from "./digits";

describe("digits", () => {
  it("normalises Persian, Arabic and Latin input to ASCII", () => {
    expect(toAscii("۰۹۱۲٣٤5")).toBe("0912345");
    expect(onlyDigits("۰۹۱۲ ۳۴۵-abc")).toBe("0912345");
  });
  it("caps length", () => expect(onlyDigits("123456789", 4)).toBe("1234"));
  it("shows Persian digits", () => {
    expect(toFa("0912")).toBe("۰۹۱۲");
    expect(formatPhone("09123456789")).toBe("۰۹۱۲ ۳۴۵ ۶۷۸۹");
  });
});

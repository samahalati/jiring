import { describe, expect, it } from "vitest";
import { aqiBand, balanceLine, dayWord, weatherLabel } from "./today";

describe("today helpers", () => {
  it("labels WMO codes and unknowns", () => {
    expect(weatherLabel(0)).toBe("آسمان صاف");
    expect(weatherLabel(63)).toBe("بارانی");
    expect(weatherLabel(96)).toBe("رعد و برق");
    expect(weatherLabel(null)).toBe("");
  });
  it("bands AQI at the US thresholds", () => {
    expect(aqiBand(50).tone).toBe("good");
    expect(aqiBand(51).tone).toBe("good");
    expect(aqiBand(101).tone).toBe("warn");
    expect(aqiBand(151).tone).toBe("bad");
    expect(aqiBand(301).label).toBe("بسیار ناسالم");
  });
  it("states the balance direction", () => {
    expect(balanceLine(0)).toBe("حساب‌هایت صاف است");
    expect(balanceLine(100_000)).toContain("طلبکاری");
    expect(balanceLine(-100_000)).toContain("بدهکاری");
  });
  it("counts days in words", () => {
    expect(dayWord(0)).toBe("امروز");
    expect(dayWord(1)).toBe("فردا");
    expect(dayWord(3)).toBe("۳ روز دیگر");
  });
});

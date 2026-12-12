import { describe, expect, it } from "vitest";
import { allocate, previewSplit, validateSplit } from "./splits";

describe("allocate", () => {
  it("never loses a rial", () => {
    for (const total of [1, 99, 100, 1_000_003]) {
      for (const w of [[1], [1, 1, 1], [2, 1, 7], [5, 5, 5, 5, 5, 3]]) {
        expect(allocate(total, w).reduce((a, b) => a + b, 0)).toBe(total);
      }
    }
  });
  it("gives the remainder to the earliest parts, like the backend", () => {
    expect(allocate(100, [1, 1, 1])).toEqual([34, 33, 33]);
  });
});

describe("previewSplit / validateSplit", () => {
  const ids = ["a", "b", "c"];
  it("equal among the included only", () => {
    const d = { mode: "equal" as const, included: { a: true, b: true, c: false }, values: {} };
    expect(previewSplit(1000, ids, d)).toEqual({ a: 500, b: 500 });
  });
  it("percent must total 100", () => {
    const d = { mode: "percent" as const, included: { a: true, b: true }, values: { a: 60, b: 30 } };
    expect(validateSplit(1000, ids, d)).toMatch(/۱۰۰/);
  });
});

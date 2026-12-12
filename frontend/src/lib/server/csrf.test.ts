import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));
const { isCrossSite } = await import("./csrf");

const req = (method: string, headers: Record<string, string> = {}) => new Request("http://app.test/api/v1/x", { method, headers });

describe("isCrossSite", () => {
  it("never blocks safe methods", () => expect(isCrossSite(req("GET", { "sec-fetch-site": "cross-site" }))).toBe(false));
  it("blocks cross-site and same-site writes", () => {
    expect(isCrossSite(req("POST", { "sec-fetch-site": "cross-site" }))).toBe(true);
    expect(isCrossSite(req("DELETE", { "sec-fetch-site": "same-site" }))).toBe(true);
  });
  it("allows same-origin writes", () => expect(isCrossSite(req("POST", { "sec-fetch-site": "same-origin" }))).toBe(false));
  it("falls back to Origin vs Host", () => {
    expect(isCrossSite(req("PUT", { origin: "https://evil.test", host: "app.test" }))).toBe(true);
    expect(isCrossSite(req("PUT", { origin: "https://app.test", host: "app.test" }))).toBe(false);
    expect(isCrossSite(req("PUT", { origin: "not a url", host: "app.test" }))).toBe(true);
  });
  it("lets header-less non-browser clients through", () => expect(isCrossSite(req("POST"))).toBe(false));
});

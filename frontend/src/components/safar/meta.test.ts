import { describe, expect, it } from "vitest";
import { geoLink, mapLink } from "./meta";

describe("map links", () => {
  it("uses coordinates when present, a text search otherwise", () => {
    expect(mapLink({ lat: 35.7, lng: 51.4, title: "x" })).toContain("mlat=35.7&mlon=51.4");
    expect(mapLink({ title: "برج میلاد" })).toContain(encodeURIComponent("برج میلاد"));
  });
  it("geo: link only exists with coordinates and escapes the label", () => {
    expect(geoLink({ title: "x" })).toBeNull();
    expect(geoLink({ lat: 35.7, lng: 51.4, title: "a)b" })).toBe("geo:35.7,51.4?q=35.7,51.4(a%20b)");
  });
});

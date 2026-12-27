import { describe, expect, it } from "vitest";
import { isSameClock, toInstant, toLocalInput } from "./zoned";

describe("toInstant", () => {
  it("reads wall-clock text in the named timezone", () => {
    expect(toInstant("2026-12-28T06:40", "Asia/Kolkata")).toBe("2026-12-28T01:10:00.000Z");
    expect(toInstant("2026-12-28T06:40", "UTC")).toBe("2026-12-28T06:40:00.000Z");
  });

  it("uses the offset in force on that date", () => {
    expect(toInstant("2026-01-15T12:00", "America/New_York")).toBe("2026-01-15T17:00:00.000Z");
    expect(toInstant("2026-07-15T12:00", "America/New_York")).toBe("2026-07-15T16:00:00.000Z");
  });

  it("is right within hours of a clock change", () => {
    // Clocks in London go forward at 01:00 UTC on 29 March 2026.
    expect(toInstant("2026-03-29T00:30", "Europe/London")).toBe("2026-03-29T00:30:00.000Z");
    expect(toInstant("2026-03-29T03:00", "Europe/London")).toBe("2026-03-29T02:00:00.000Z");
  });

  it("refuses text that is not a date", () => {
    expect(() => toInstant("soon", "UTC")).toThrow(RangeError);
  });
});

describe("toLocalInput", () => {
  it("undoes toInstant", () => {
    for (const zone of ["Asia/Kolkata", "America/New_York", "Pacific/Auckland"]) {
      expect(toLocalInput(toInstant("2026-12-31T23:45", zone), zone)).toBe("2026-12-31T23:45");
    }
  });

  it("writes midnight as 00:00, not 24:00", () => {
    expect(toLocalInput("2026-12-27T18:30:00Z", "Asia/Kolkata")).toBe("2026-12-28T00:00");
  });
});

describe("isSameClock", () => {
  const winter = new Date("2026-12-27T12:00:00Z");

  it("treats old and new names of a zone as one", () => {
    expect(isSameClock("Asia/Calcutta", "Asia/Kolkata", winter)).toBe(true);
  });

  it("tells different clocks apart", () => {
    expect(isSameClock("UTC", "Asia/Kolkata", winter)).toBe(false);
  });

  it("goes by the offset today, so London differs from UTC only in summer", () => {
    expect(isSameClock("UTC", "Europe/London", winter)).toBe(true);
    expect(isSameClock("UTC", "Europe/London", new Date("2026-07-01T12:00:00Z"))).toBe(false);
  });
});

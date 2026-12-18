// Unit tests for the pure formatting helpers used by every panel.
import { describe, expect, it } from "vitest";
import { durationText, isCritical, simClock, timeOfDay } from "./format.js";

describe("simClock", () => {
  it("shows day 1 at the start of the simulation", () => {
    expect(simClock(0)).toBe("Day 1, 00:00");
  });
  it("rolls the day counter over at 86400 seconds", () => {
    expect(simClock(86400 + 3600 * 8 + 300)).toBe("Day 2, 08:05");
  });
});

describe("timeOfDay", () => {
  it("returns a dash for missing times", () => {
    expect(timeOfDay(null)).toBe("—");
    expect(timeOfDay(undefined)).toBe("—");
  });
  it("formats the time of day with two-digit fields", () => {
    expect(timeOfDay(3600 * 9 + 60 * 4)).toBe("09:04");
  });
});

describe("durationText", () => {
  it("returns a dash for missing or non-finite values", () => {
    expect(durationText(null)).toBe("—");
    expect(durationText(undefined)).toBe("—");
    expect(durationText(Number.NaN)).toBe("—");
  });
  it("shows seconds only below one minute", () => {
    expect(durationText(45)).toBe("45 s");
  });
  it("shows minutes and zero-padded seconds", () => {
    expect(durationText(247)).toBe("4 min 07 s");
  });
  it("clamps negative durations to zero", () => {
    expect(durationText(-5)).toBe("0 s");
  });
});

describe("isCritical", () => {
  it("is true only for severe incidents nobody is attending", () => {
    expect(isCritical({ severity: 5, status: "waiting" })).toBe(true);
    expect(isCritical({ severity: 5, status: "assigned" })).toBe(false);
    expect(isCritical({ severity: 3, status: "waiting" })).toBe(false);
  });
});

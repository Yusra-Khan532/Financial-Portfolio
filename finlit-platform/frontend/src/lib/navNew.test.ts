// Task #136: "ETF portfolio" sits in the workspace menu right after MF portfolio, with a NEW tag (task #542 item 17: for 14 days from the day added).
import { describe, expect, it } from "vitest";
import { HEADER_MENUS, isNew, newSince } from "./nav";

describe("the ETF portfolio in the workspace menu", () => {
  const items = HEADER_MENUS.find((m) => m.id === "mine")!.cols.flat().flatMap((g) => g.items);
  const at = items.findIndex((i) => i.to === "/etf-portfolio");
  it("comes right after MF portfolio", () => { expect(items[at - 1].to).toBe("/mf-portfolio"); expect(items[at].label).toBe("ETF portfolio"); });
  it("is tagged new from 15 Nov 2026, the day it was added, through the 14 days after it (India time), then not", () => {
    expect(items[at].added).toBe("2026-11-15");
    expect(isNew(items[at], Date.parse("2026-11-14T23:59:00+05:30"))).toBe(false);
    expect(isNew(items[at], Date.parse("2026-11-16T10:00:00+05:30"))).toBe(true);
    expect(isNew(items[at], Date.parse("2026-11-29T23:59:00+05:30"))).toBe(true);
    expect(isNew(items[at], Date.parse("2026-11-30T00:00:00+05:30"))).toBe(false);
    expect(newSince("2026-11-15", Date.parse("2026-11-29T12:00:00+05:30"))).toBe(true);
    expect(newSince(undefined)).toBe(false);
  });
});

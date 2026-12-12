// Task #656 ("Tour position"): the placement rules of the page tour. Screen 1440 x 900 with the site header and the section strip ending at 128 px.
import { describe, expect, it } from "vitest";
import { placeTourCard, tourFits, tourGone, tourScrollY, type TourBox } from "./pageTour";

const box = (top: number, height: number, left = 200, width = 600): TourBox => ({ top, bottom: top + height, left, width, height });
const VW = 1440, VH = 900, INSET = 128, CARD_W = 340, CARD_H = 134;

describe("tourScrollY: scroll so the target and its card fit under the strip", () => {
  it("centres a target and its card in the room below the strip (the bug: step 1 measured mid-scroll and drawn off screen)", () => {
    // target 150 px tall, 2000 px down the page while the reader sits at 1200
    const y = tourScrollY(1200, box(2000 - 1200, 150), CARD_H, VH, INSET);
    const top = 2000 - y; // where the target lands
    const room = VH - INSET - 12, pair = 150 + 12 + CARD_H;
    expect(top).toBe(Math.round(INSET + (room - pair) / 2));
    expect(top + 150 + 12 + CARD_H).toBeLessThanOrEqual(VH - 12);
  });
  it("puts a target taller than the screen at the top of the room", () => {
    const y = tourScrollY(0, box(3000, 1400), CARD_H, VH, INSET);
    expect(3000 - y).toBe(INSET + 8);
  });
  it("never scrolls above the page top or past its end", () => {
    expect(tourScrollY(0, box(100, 80), CARD_H, VH, INSET)).toBe(0);
    expect(tourScrollY(5000, box(700, 60), CARD_H, VH, INSET, 5200)).toBe(5200);
  });
});

describe("placeTourCard: below, above when there is no room, over only for a too-tall target", () => {
  it("sits below the target, its arrow at the target's centre", () => {
    const p = placeTourCard(box(300, 150), CARD_W, CARD_H, VW, VH, INSET);
    expect(p.side).toBe("below");
    expect(p.y).toBe(462);
    expect(p.x + p.ax).toBe(500);
  });
  it("flips above when the room below is short (the bug: step 8 Sources pinned to the bottom edge over the footer)", () => {
    const p = placeTourCard(box(760, 60), CARD_W, CARD_H, VW, VH, INSET);
    expect(p.side).toBe("above");
    expect(p.y + CARD_H).toBe(748);
  });
  it("sits over the visible lower edge of a target taller than the screen, never off screen", () => {
    const p = placeTourCard(box(136, 1300), CARD_W, CARD_H, VW, VH, INSET);
    expect(p.side).toBe("over");
    expect(p.y).toBeGreaterThanOrEqual(INSET + 8);
    expect(p.y + CARD_H).toBeLessThanOrEqual(VH - 12);
  });
  it("keeps the card inside a 390 px phone screen", () => {
    const p = placeTourCard(box(300, 100, 0, 390), 366, 146, 390, 844, 120);
    expect(p.x).toBe(12);
    expect(p.x + 366).toBeLessThanOrEqual(390 - 12);
  });
});

describe("tourFits and tourGone", () => {
  it("does not scroll when the target and the card already fit", () => {
    expect(tourFits(box(300, 150), CARD_H, VH, INSET)).toBe(true);
    expect(tourFits(box(60, 150), CARD_H, VH, INSET)).toBe(false); // under the strip
    expect(tourFits(box(700, 150), CARD_H, VH, INSET)).toBe(true); // the card fits above it
    expect(tourFits(box(140, 740), CARD_H, VH, INSET)).toBe(false); // no room above or below
  });
  it("calls a target gone once it has left the screen below the strip", () => {
    expect(tourGone(box(-300, 400), VH, INSET)).toBe(true);
    expect(tourGone(box(950, 100), VH, INSET)).toBe(true);
    expect(tourGone(box(100, 200), VH, INSET)).toBe(false);
  });
});
